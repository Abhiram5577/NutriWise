"""
Restriction-Aware Recipe Recommendation Service.

Integrates with TheMealDB open public API (`search.php` / `lookup.php`) with
short-timeout async HTTP calls, in-memory caching, strict dietary/allergen
filtering, and authentic step-by-step local culinary fallbacks for all
personalized meal-plan dishes.
"""

import re
from typing import Any, Dict, List, Optional, Set

import httpx

from app.services.food_recommendation_service import (
    normalize_dietary_preference,
    parse_allergens,
)

THEMEALDB_BASE = "https://www.themealdb.com/api/json/v1/1"
_RECIPE_CACHE: Dict[str, Any] = {}

NON_VEG_MEAT_KEYWORDS = {
    "beef", "pork", "chicken", "lamb", "mutton", "turkey", "duck",
    "bacon", "ham", "sausage", "prosciutto", "veal", "venison", "goat", "meat",
}
FISH_KEYWORDS = {
    "fish", "salmon", "tuna", "cod", "sardine", "sardines", "rohu",
    "shrimp", "prawn", "crab", "lobster", "anchovy", "mackerel", "tilapia", "seafood",
}
EGG_KEYWORDS = {"egg", "eggs", "mayonnaise"}
DAIRY_KEYWORDS = {
    "milk", "butter", "ghee", "cream", "cheese", "paneer", "curd",
    "dahi", "yogurt", "yoghurt", "whey", "casein", "parmesan", "mozzarella", "cheddar",
}

# Authentic step-by-step culinary recipes covering all MealPlanner dishes
LOCAL_CULINARY_RECIPES: List[Dict[str, Any]] = [
    {
        "recipe_id": "local_ragi_porridge",
        "title": "Ragi & Sesame Energy Porridge with Fortified Soy Milk",
        "category": "Breakfast",
        "cuisine": "Indian",
        "prep_time_minutes": 12,
        "servings": 1,
        "target_nutrients": ["calcium", "iron", "vitamin_d", "vitamin_b12", "magnesium", "vitamin_b6"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": ["soy", "sesame"],
        "ingredients": [
            {"name": "Ragi (finger millet) flour", "measure": "3 tbsp (35g)"},
            {"name": "Fortified unsweetened soy milk", "measure": "1 cup (240ml)"},
            {"name": "Water", "measure": "1/2 cup (120ml)"},
            {"name": "Roasted sesame seeds (til)", "measure": "1 tbsp (10g)"},
            {"name": "Ripe banana, sliced", "measure": "1 medium"},
            {"name": "Green cardamom powder", "measure": "1/4 tsp"},
        ],
        "instructions": [
            "Whisk ragi flour into cold water in a saucepan until completely smooth and lump-free.",
            "Bring to a gentle simmer over medium-low heat, stirring continuously for 4-5 minutes until thick and glossy.",
            "Pour in fortified soy milk and cardamom powder; simmer 2 more minutes without boiling vigorously.",
            "Transfer to a bowl and top with sliced banana and roasted sesame seeds.",
        ],
    },
    {
        "recipe_id": "local_moong_chilla",
        "title": "Moong Dal Chilla with Moringa & Tomato Chutney",
        "category": "Breakfast",
        "cuisine": "Indian",
        "prep_time_minutes": 20,
        "servings": 1,
        "target_nutrients": ["folate", "iron", "vitamin_c", "vitamin_a", "magnesium", "vitamin_b6"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": [],
        "ingredients": [
            {"name": "Yellow moong dal (soaked 2 hrs)", "measure": "1/2 cup dry"},
            {"name": "Fresh moringa (drumstick) leaves, chopped", "measure": "1/2 cup"},
            {"name": "Ripe tomatoes", "measure": "2 medium"},
            {"name": "Fresh amla (deseeded)", "measure": "1 small"},
            {"name": "Ginger & cumin seeds", "measure": "1 tsp each"},
            {"name": "Cold-pressed oil", "measure": "1 tsp"},
        ],
        "instructions": [
            "Blend soaked moong dal with ginger, cumin, and a splash of water into a smooth pourable batter.",
            "Fold finely chopped moringa leaves and a pinch of salt into the batter.",
            "Blend tomatoes, deseeded amla, and salt into a bright Vitamin-C-rich chutney.",
            "Ladle batter onto a hot non-stick tawa, drizzle 1/2 tsp oil, and cook 2-3 minutes per side until golden.",
            "Serve hot with the fresh tomato-amla chutney.",
        ],
    },
    {
        "recipe_id": "local_fortified_oats",
        "title": "Fortified Oats Bowl with Pumpkin Seeds & Guava",
        "category": "Breakfast",
        "cuisine": "Fusion",
        "prep_time_minutes": 10,
        "servings": 1,
        "target_nutrients": ["iron", "zinc", "magnesium", "vitamin_c", "vitamin_d", "vitamin_b6"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "nut_free"],
        "allergens": [],
        "ingredients": [
            {"name": "Rolled oats", "measure": "1/2 cup (45g)"},
            {"name": "Fortified oat milk", "measure": "1 cup (240ml)"},
            {"name": "Roasted pumpkin seeds", "measure": "2 tbsp (20g)"},
            {"name": "Fresh guava (amrood), diced", "measure": "1 medium"},
            {"name": "Cinnamon powder", "measure": "1/4 tsp"},
        ],
        "instructions": [
            "Combine rolled oats, fortified oat milk, and cinnamon in a small pot.",
            "Simmer over medium heat for 5 minutes, stirring occasionally until creamy.",
            "Spoon into a bowl and top with diced fresh guava and roasted pumpkin seeds for zinc and iron absorption.",
        ],
    },
    {
        "recipe_id": "local_poha_peas",
        "title": "Poha with Green Peas, Curry Leaves & Lemon",
        "category": "Breakfast",
        "cuisine": "Indian",
        "prep_time_minutes": 15,
        "servings": 1,
        "target_nutrients": ["iron", "vitamin_c", "vitamin_a", "folate", "vitamin_b6"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": [],
        "ingredients": [
            {"name": "Thick flattened rice (poha)", "measure": "1 cup (70g)"},
            {"name": "Green peas", "measure": "1/3 cup"},
            {"name": "Finely diced carrots", "measure": "1/4 cup"},
            {"name": "Fresh curry leaves & mustard seeds", "measure": "10 leaves + 1/2 tsp"},
            {"name": "Fresh lemon juice", "measure": "1 tbsp"},
        ],
        "instructions": [
            "Rinse poha in a colander under running water and drain thoroughly so grains stay fluffy.",
            "Heat 1 tsp oil in a pan; splutter mustard seeds and curry leaves, then saute carrots and peas for 3-4 minutes.",
            "Add turmeric, salt, and drained poha; toss gently and steam covered for 2 minutes.",
            "Turn off heat and squeeze fresh lemon juice over the poha to enhance non-heme iron absorption.",
        ],
    },
    {
        "recipe_id": "local_curd_chia_bowl",
        "title": "Curd & Berry Chia Bowl with Roasted Almonds",
        "category": "Breakfast",
        "cuisine": "Indian",
        "prep_time_minutes": 8,
        "servings": 1,
        "target_nutrients": ["calcium", "vitamin_b12", "magnesium", "vitamin_c"],
        "dietary_tags": ["vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "gluten_free"],
        "allergens": ["dairy", "tree_nuts"],
        "ingredients": [
            {"name": "Plain curd (dahi)", "measure": "1 cup (245g)"},
            {"name": "Chia seeds (pre-soaked 15 mins)", "measure": "1 tbsp"},
            {"name": "Mixed berries", "measure": "1/2 cup"},
            {"name": "Roasted almonds, sliced", "measure": "15g"},
        ],
        "instructions": [
            "Whisk plain curd in a bowl until smooth.",
            "Fold in pre-soaked chia seeds.",
            "Top with fresh berries and sliced roasted almonds and serve chilled.",
        ],
    },
    {
        "recipe_id": "local_spinach_omelette",
        "title": "Spinach & Herb Masala Omelette with Whole-Grain Toast",
        "category": "Breakfast",
        "cuisine": "Indian",
        "prep_time_minutes": 10,
        "servings": 1,
        "target_nutrients": ["vitamin_b12", "vitamin_d", "vitamin_a", "folate", "iron", "vitamin_c"],
        "dietary_tags": ["eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "nut_free"],
        "allergens": ["egg", "gluten"],
        "ingredients": [
            {"name": "Whole eggs", "measure": "2 large"},
            {"name": "Chopped spinach (palak)", "measure": "1/2 cup"},
            {"name": "Red bell pepper, diced", "measure": "1/4 cup"},
            {"name": "Whole-wheat bread", "measure": "2 slices"},
        ],
        "instructions": [
            "Saute spinach and diced bell pepper in 1 tsp olive oil for 2 minutes until wilted.",
            "Whisk eggs with turmeric, black pepper, and salt, then pour over the vegetables.",
            "Cook 2-3 minutes until set, fold, and serve with toasted whole-wheat bread.",
        ],
    },
    {
        "recipe_id": "local_palak_rajma",
        "title": "Palak Rajma Masala with Brown Rice & Lemon Salad",
        "category": "Lunch",
        "cuisine": "Indian",
        "prep_time_minutes": 25,
        "servings": 1,
        "target_nutrients": ["iron", "folate", "vitamin_c", "magnesium", "zinc", "vitamin_a"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": [],
        "ingredients": [
            {"name": "Cooked rajma (red kidney beans)", "measure": "1 cup (175g)"},
            {"name": "Fresh spinach (palak), blanched & pureed", "measure": "1.5 cups"},
            {"name": "Cooked brown rice", "measure": "1 cup"},
            {"name": "Red bell pepper & cucumber, diced", "measure": "1/2 cup"},
            {"name": "Fresh lemon juice", "measure": "1 tbsp"},
            {"name": "Ginger-garlic paste, cumin, coriander powder", "measure": "1 tsp each"},
        ],
        "instructions": [
            "Blanch spinach in boiling water for 60 seconds, transfer to cold water, and blend into a bright green puree.",
            "Saute cumin, ginger-garlic paste, and coriander powder in 1 tsp oil for 1-2 minutes.",
            "Add cooked rajma and spinach puree; simmer 8-10 minutes until thick and aromatic.",
            "Toss diced bell pepper and cucumber with lemon juice and serve alongside brown rice and palak rajma.",
        ],
    },
    {
        "recipe_id": "local_chole_moringa",
        "title": "Chole & Moringa Bowl with Millet Roti",
        "category": "Lunch",
        "cuisine": "Indian",
        "prep_time_minutes": 25,
        "servings": 1,
        "target_nutrients": ["folate", "zinc", "vitamin_b6", "iron", "calcium", "vitamin_a"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": [],
        "ingredients": [
            {"name": "Cooked chole (chickpeas)", "measure": "1 cup (164g)"},
            {"name": "Chopped moringa leaves", "measure": "1/2 cup"},
            {"name": "Bajra or jowar millet flour", "measure": "1/2 cup"},
            {"name": "Grated carrots & coriander", "measure": "1/2 cup"},
            {"name": "Amchur (dried mango powder) & cumin", "measure": "1/2 tsp each"},
        ],
        "instructions": [
            "Knead millet flour with warm water and half the chopped moringa leaves into a soft dough; roll and roast 2 rotis on a hot tawa.",
            "Simmer cooked chickpeas with tomato, cumin, amchur, and remaining moringa leaves for 8 minutes.",
            "Serve the chole bowl with millet rotis and grated carrot-coriander slaw.",
        ],
    },
    {
        "recipe_id": "local_masoor_yeast",
        "title": "Masoor Dal Tadka with Nutritional Yeast & Steamed Greens",
        "category": "Lunch",
        "cuisine": "Indian",
        "prep_time_minutes": 20,
        "servings": 1,
        "target_nutrients": ["vitamin_b12", "folate", "iron", "magnesium", "zinc"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": [],
        "ingredients": [
            {"name": "Red lentils (masoor dal)", "measure": "1/2 cup dry"},
            {"name": "Fortified nutritional yeast", "measure": "2 tbsp (10g)"},
            {"name": "Spinach (palak), chopped", "measure": "1 cup"},
            {"name": "Garlic cloves, minced", "measure": "2 cloves"},
            {"name": "Cooked rice", "measure": "1 cup"},
        ],
        "instructions": [
            "Boil rinsed masoor dal with turmeric and water until soft (about 12 minutes).",
            "Prepare tadka with garlic, cumin, and chopped spinach; stir into the cooked dal.",
            "Turn off heat and stir in fortified nutritional yeast for savory flavor and Vitamin B12.",
            "Serve warm with steamed rice.",
        ],
    },
    {
        "recipe_id": "local_tofu_sesame",
        "title": "Calcium-Set Tofu & Sesame Stir-Fry with Quinoa",
        "category": "Lunch",
        "cuisine": "Asian-Fusion",
        "prep_time_minutes": 18,
        "servings": 1,
        "target_nutrients": ["calcium", "vitamin_d", "vitamin_c", "iron", "magnesium"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": ["soy", "sesame"],
        "ingredients": [
            {"name": "Calcium-set firm tofu, cubed", "measure": "150g"},
            {"name": "Broccoli florets & red bell pepper", "measure": "1 cup"},
            {"name": "UV-exposed mushrooms, sliced", "measure": "1/2 cup"},
            {"name": "Roasted sesame seeds", "measure": "1 tbsp"},
            {"name": "Cooked quinoa", "measure": "1 cup"},
        ],
        "instructions": [
            "Pan-sear cubed calcium-set tofu in 1 tsp sesame oil until crisp and golden.",
            "Add mushrooms, broccoli, and bell pepper; stir-fry on high heat for 4-5 minutes.",
            "Splash with tamari/soy sauce and ginger, toss with toasted sesame seeds, and serve over quinoa.",
        ],
    },
    {
        "recipe_id": "local_palak_paneer",
        "title": "Palak Paneer with Whole-Wheat Roti & Dahi",
        "category": "Lunch",
        "cuisine": "Indian",
        "prep_time_minutes": 25,
        "servings": 1,
        "target_nutrients": ["calcium", "vitamin_b12", "iron", "zinc", "folate"],
        "dietary_tags": ["vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "nut_free"],
        "allergens": ["dairy", "gluten"],
        "ingredients": [
            {"name": "Paneer, cubed", "measure": "100g"},
            {"name": "Spinach (palak), pureed", "measure": "2 cups"},
            {"name": "Plain curd (dahi)", "measure": "1/2 cup"},
            {"name": "Whole-wheat rotis", "measure": "2 medium"},
        ],
        "instructions": [
            "Saute ginger, garlic, and cumin, then add blanched spinach puree and simmer 5 minutes.",
            "Fold in cubed paneer and cook gently for 3-4 minutes.",
            "Serve hot with whole-wheat rotis and a side bowl of curd.",
        ],
    },
    {
        "recipe_id": "local_rohu_curry",
        "title": "Grilled Rohu Fish Curry with Brown Rice & Carrot Salad",
        "category": "Lunch",
        "cuisine": "Indian",
        "prep_time_minutes": 25,
        "servings": 1,
        "target_nutrients": ["vitamin_d", "vitamin_b12", "vitamin_b6", "vitamin_a", "zinc"],
        "dietary_tags": ["pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": ["fish"],
        "ingredients": [
            {"name": "Rohu fish fillet", "measure": "120g"},
            {"name": "Turmeric & mustard paste", "measure": "1 tsp each"},
            {"name": "Cooked brown rice", "measure": "1 cup"},
            {"name": "Grated carrots with lemon", "measure": "1/2 cup"},
        ],
        "instructions": [
            "Rub rohu fillet with turmeric and salt and pan-sear 3 minutes per side.",
            "Simmer gently in a light mustard-tomato broth for 5 minutes.",
            "Serve with brown rice and lemon-dressed grated carrots.",
        ],
    },
    {
        "recipe_id": "local_sweet_potato_tahini",
        "title": "Baked Sweet Potato & Black Chickpea Bowl with Tahini",
        "category": "Dinner",
        "cuisine": "Mediterranean-Indian",
        "prep_time_minutes": 30,
        "servings": 1,
        "target_nutrients": ["vitamin_a", "calcium", "folate", "iron", "vitamin_b6", "vitamin_c"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": ["sesame"],
        "ingredients": [
            {"name": "Sweet potato", "measure": "1 medium (150g)"},
            {"name": "Cooked black or white chickpeas", "measure": "3/4 cup"},
            {"name": "Baby spinach", "measure": "1 cup"},
            {"name": "Sesame tahini", "measure": "1.5 tbsp"},
            {"name": "Lemon juice & garlic", "measure": "1 tbsp + 1 clove"},
        ],
        "instructions": [
            "Pierce sweet potato and bake or air-fry at 200°C for 25 minutes until tender inside.",
            "Warm chickpeas with cumin and wilt spinach in a skillet for 2 minutes.",
            "Whisk tahini with lemon juice, minced garlic, and warm water into a creamy dressing.",
            "Split the baked sweet potato, stuff with chickpeas and spinach, and drizzle with tahini.",
        ],
    },
    {
        "recipe_id": "local_moringa_khichdi",
        "title": "Moringa & Yellow Lentil Khichdi with Roasted Mushrooms",
        "category": "Dinner",
        "cuisine": "Indian",
        "prep_time_minutes": 22,
        "servings": 1,
        "target_nutrients": ["vitamin_d", "folate", "iron", "vitamin_a", "calcium", "magnesium"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": [],
        "ingredients": [
            {"name": "Yellow moong dal & rice", "measure": "1/3 cup each"},
            {"name": "Moringa leaves & diced carrots", "measure": "1/2 cup each"},
            {"name": "UV-exposed mushrooms, sliced", "measure": "1 cup"},
            {"name": "Cumin, turmeric & olive oil", "measure": "1/2 tsp + 1 tsp"},
        ],
        "instructions": [
            "Pressure-cook rinsed moong dal, rice, carrots, turmeric, and 2.5 cups water for 3 whistles.",
            "Stir chopped moringa leaves into the hot khichdi so they wilt gently and retain folate.",
            "Pan-roast sliced UV mushrooms with cumin in 1 tsp oil and serve over the khichdi.",
        ],
    },
    {
        "recipe_id": "local_ragi_dosa",
        "title": "Ragi Dosa with Sambar & Nutritional Yeast Chutney",
        "category": "Dinner",
        "cuisine": "South Indian",
        "prep_time_minutes": 20,
        "servings": 1,
        "target_nutrients": ["calcium", "vitamin_b12", "iron", "folate", "magnesium"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": [],
        "ingredients": [
            {"name": "Ragi flour & rice flour", "measure": "1/2 cup + 2 tbsp"},
            {"name": "Drumstick sambar (toor dal)", "measure": "1 cup"},
            {"name": "Roasted chana dal", "measure": "1/4 cup"},
            {"name": "Fortified nutritional yeast", "measure": "1.5 tbsp"},
        ],
        "instructions": [
            "Whisk ragi flour, rice flour, cumin, salt, and water into a thin dosa batter; rest 10 minutes.",
            "Blend roasted chana dal, nutritional yeast, green chili, and water into a B12-rich chutney.",
            "Pour batter onto a hot tawa to make crisp dosas and serve with hot drumstick sambar and chutney.",
        ],
    },
    {
        "recipe_id": "local_sprouted_pulao",
        "title": "Sprouted Moong & Bell Pepper Pulao with Pumpkin Seeds",
        "category": "Dinner",
        "cuisine": "Indian",
        "prep_time_minutes": 22,
        "servings": 1,
        "target_nutrients": ["zinc", "vitamin_c", "vitamin_a", "magnesium", "iron", "folate"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": [],
        "ingredients": [
            {"name": "Sprouted green moong", "measure": "3/4 cup"},
            {"name": "Basmati rice", "measure": "1/2 cup dry"},
            {"name": "Red bell pepper & carrots, diced", "measure": "1/2 cup each"},
            {"name": "Roasted pumpkin seeds", "measure": "2 tbsp"},
        ],
        "instructions": [
            "Saute whole spices, carrots, and sprouted moong in 1 tsp oil for 2 minutes.",
            "Add rinsed basmati rice and 1 cup water; cook covered for 12 minutes until tender.",
            "Fold in raw diced red bell pepper for Vitamin C crunch and top with roasted pumpkin seeds.",
        ],
    },
    {
        "recipe_id": "local_paneer_tikka_bowl",
        "title": "Paneer & Bell Pepper Tikka Bowl with Mint Dahi",
        "category": "Dinner",
        "cuisine": "Indian",
        "prep_time_minutes": 20,
        "servings": 1,
        "target_nutrients": ["calcium", "vitamin_b12", "vitamin_c", "zinc"],
        "dietary_tags": ["vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "gluten_free", "nut_free"],
        "allergens": ["dairy"],
        "ingredients": [
            {"name": "Paneer cubes", "measure": "100g"},
            {"name": "Red bell pepper & onion", "measure": "1 cup"},
            {"name": "Plain curd (dahi) & mint", "measure": "1/2 cup"},
            {"name": "Cooked millet", "measure": "1 cup"},
        ],
        "instructions": [
            "Toss paneer and bell peppers with spiced curd marinade and grill or pan-sear until charred.",
            "Serve over cooked millet with cooling mint-coriander dahi.",
        ],
    },
    {
        "recipe_id": "local_baked_sardines",
        "title": "Herb-Baked Sardines with Roasted Sweet Potato & Kale",
        "category": "Dinner",
        "cuisine": "Mediterranean",
        "prep_time_minutes": 25,
        "servings": 1,
        "target_nutrients": ["vitamin_d", "vitamin_b12", "calcium", "vitamin_a", "iron"],
        "dietary_tags": ["pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": ["fish"],
        "ingredients": [
            {"name": "Fresh sardines", "measure": "120g"},
            {"name": "Sweet potato cubes", "measure": "1 cup"},
            {"name": "Kale or spinach", "measure": "1.5 cups"},
            {"name": "Olive oil, garlic & lemon", "measure": "1 tbsp + 2 cloves"},
        ],
        "instructions": [
            "Roast sweet potato cubes at 200°C for 20 minutes.",
            "Season sardines with garlic, herbs, and lemon and bake for the final 10 minutes.",
            "Saute kale in olive oil for 2 minutes and plate everything together.",
        ],
    },
    {
        "recipe_id": "local_guava_pumpkin_snack",
        "title": "Fresh Guava & Roasted Pumpkin Seeds",
        "category": "Snack",
        "cuisine": "Indian",
        "prep_time_minutes": 5,
        "servings": 1,
        "target_nutrients": ["vitamin_c", "zinc", "magnesium", "iron"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": [],
        "ingredients": [
            {"name": "Fresh ripe guava (amrood)", "measure": "1 medium (150g)"},
            {"name": "Roasted pumpkin seeds", "measure": "2 tbsp (25g)"},
            {"name": "Pinch of black salt", "measure": "to taste"},
        ],
        "instructions": [
            "Slice fresh guava into wedges and dust lightly with black salt.",
            "Serve alongside dry-roasted pumpkin seeds for a Vitamin C + Zinc + Magnesium boost.",
        ],
    },
    {
        "recipe_id": "local_soy_smoothie",
        "title": "Fortified Soy Milk & Banana Smoothie with Nutritional Yeast",
        "category": "Snack",
        "cuisine": "Everyday",
        "prep_time_minutes": 5,
        "servings": 1,
        "target_nutrients": ["vitamin_b12", "vitamin_d", "calcium", "vitamin_b6"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": ["soy"],
        "ingredients": [
            {"name": "Chilled fortified soy milk", "measure": "1 cup (240ml)"},
            {"name": "Ripe banana", "measure": "1 medium"},
            {"name": "Fortified nutritional yeast", "measure": "1 tbsp (5g)"},
            {"name": "Cinnamon", "measure": "1/4 tsp"},
        ],
        "instructions": [
            "Combine soy milk, banana, nutritional yeast, and cinnamon in a blender.",
            "Blend 30 seconds until frothy and serve immediately.",
        ],
    },
    {
        "recipe_id": "local_chana_til_snack",
        "title": "Roasted Chana & Til (Sesame) Chikki Bite with Orange",
        "category": "Snack",
        "cuisine": "Indian",
        "prep_time_minutes": 5,
        "servings": 1,
        "target_nutrients": ["calcium", "iron", "vitamin_c", "folate"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": ["sesame"],
        "ingredients": [
            {"name": "Roasted Bengal gram (chana)", "measure": "1/4 cup"},
            {"name": "Sesame-jaggery til chikki", "measure": "1 small piece (20g)"},
            {"name": "Fresh orange", "measure": "1 medium"},
        ],
        "instructions": [
            "Peel and segment the fresh orange.",
            "Pair with roasted chana and sesame chikki so Vitamin C enhances iron uptake.",
        ],
    },
    {
        "recipe_id": "local_amla_chaat",
        "title": "Amla-Carrot Vitality Shots with Sprouted Chickpea Chaat",
        "category": "Snack",
        "cuisine": "Indian",
        "prep_time_minutes": 10,
        "servings": 1,
        "target_nutrients": ["vitamin_c", "vitamin_a", "folate", "zinc", "vitamin_b6"],
        "dietary_tags": ["vegan", "vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "dairy_free", "gluten_free", "nut_free"],
        "allergens": [],
        "ingredients": [
            {"name": "Fresh amla & carrots", "measure": "1 amla + 1 carrot"},
            {"name": "Sprouted chickpeas", "measure": "1/2 cup"},
            {"name": "Lemon juice & chaat masala", "measure": "1 tsp each"},
        ],
        "instructions": [
            "Blend deseeded amla and chopped carrot with 1/4 cup water; strain into a shot glass.",
            "Toss sprouted chickpeas with lemon juice and chaat masala and serve together.",
        ],
    },
    {
        "recipe_id": "local_chaas_almonds",
        "title": "Spiced Chaas (Buttermilk) & Roasted Almonds",
        "category": "Snack",
        "cuisine": "Indian",
        "prep_time_minutes": 5,
        "servings": 1,
        "target_nutrients": ["calcium", "vitamin_b12", "magnesium"],
        "dietary_tags": ["vegetarian", "eggetarian", "pescatarian", "non_vegetarian", "gluten_free"],
        "allergens": ["dairy", "tree_nuts"],
        "ingredients": [
            {"name": "Plain curd (dahi) whisked with cold water", "measure": "1/2 cup curd + 1/2 cup water"},
            {"name": "Roasted cumin & fresh mint", "measure": "1/2 tsp + 4 leaves"},
            {"name": "Roasted almonds", "measure": "15g"},
        ],
        "instructions": [
            "Whisk curd with chilled water, roasted cumin, and crushed mint until frothy.",
            "Serve alongside a small handful of roasted almonds.",
        ],
    },
]


def _classify_external_dietary_tags(meal_dict: Dict[str, Any], ingredients: List[Dict[str, str]]) -> List[str]:
    """Infer strict dietary tags for a TheMealDB meal from its category, tags, and ingredients."""
    category = (meal_dict.get("strCategory") or "").lower()
    tags_raw = (meal_dict.get("strTags") or "").lower()
    ing_text = " ".join(i["name"].lower() for i in ingredients) + " " + (meal_dict.get("strMeal") or "").lower()

    has_meat = category in ("beef", "chicken", "lamb", "pork", "goat") or any(
        re.search(rf"\b{kw}\b", ing_text) for kw in NON_VEG_MEAT_KEYWORDS
    )
    has_fish = category == "seafood" or any(
        re.search(rf"\b{kw}\b", ing_text) for kw in FISH_KEYWORDS
    )
    has_egg = any(re.search(rf"\b{kw}\b", ing_text) for kw in EGG_KEYWORDS)
    has_dairy = any(re.search(rf"\b{kw}\b", ing_text) for kw in DAIRY_KEYWORDS)

    tags: List[str] = ["non_vegetarian"]
    if not has_meat:
        tags.append("pescatarian")
    if not has_meat and not has_fish:
        tags.append("eggetarian")
    if not has_meat and not has_fish and not has_egg:
        tags.append("vegetarian")
    if not has_meat and not has_fish and not has_egg and not has_dairy and (
        category == "vegan" or "vegan" in tags_raw or not has_dairy
    ):
        tags.append("vegan")
    if not has_dairy:
        tags.append("dairy_free")
    return tags


def _split_instructions(raw_text: Optional[str]) -> List[str]:
    """Convert raw instruction paragraph into clean ordered preparation steps."""
    if not raw_text:
        return []
    lines = [re.sub(r"^(step\s*\d+[:.)\-]?\s*|\d+[:.)]\s*)", "", ln.strip(), flags=re.I) for ln in raw_text.splitlines()]
    steps = [ln for ln in lines if len(ln) > 3]
    if len(steps) <= 1 and raw_text:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", raw_text.strip()) if len(s.strip()) > 3]
        return sentences
    return steps


def _normalize_themealdb_meal(meal: Dict[str, Any]) -> Dict[str, Any]:
    ingredients: List[Dict[str, str]] = []
    for idx in range(1, 21):
        name = (meal.get(f"strIngredient{idx}") or "").strip()
        measure = (meal.get(f"strMeasure{idx}") or "").strip()
        if name:
            ingredients.append({"name": name, "measure": measure or "to taste"})

    dietary_tags = _classify_external_dietary_tags(meal, ingredients)
    return {
        "recipe_id": f"themealdb_{meal.get('idMeal')}",
        "source": "themealdb",
        "title": meal.get("strMeal") or "Recipe",
        "category": meal.get("strCategory") or "Main",
        "cuisine": meal.get("strArea") or "International",
        "prep_time_minutes": 25,
        "servings": 2,
        "ingredients": ingredients,
        "instructions": _split_instructions(meal.get("strInstructions")),
        "image_url": meal.get("strMealThumb"),
        "source_url": meal.get("strSource") or meal.get("strYoutube"),
        "dietary_tags": dietary_tags,
    }


def _normalize_local_recipe(recipe: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "recipe_id": recipe["recipe_id"],
        "source": "nutriwise_culinary",
        "title": recipe["title"],
        "category": recipe["category"],
        "cuisine": recipe["cuisine"],
        "prep_time_minutes": recipe["prep_time_minutes"],
        "servings": recipe["servings"],
        "ingredients": recipe["ingredients"],
        "instructions": recipe["instructions"],
        "image_url": None,
        "source_url": None,
        "dietary_tags": recipe["dietary_tags"],
    }


def _recipe_allowed(recipe: Dict[str, Any], diet_tag: str, excluded_allergens: Set[str]) -> bool:
    if diet_tag != "omnivore" and diet_tag not in recipe.get("dietary_tags", []):
        return False
    ing_text = " ".join(i["name"].lower() for i in recipe.get("ingredients", []))
    full_text = f"{recipe['title'].lower()} {ing_text}"
    for alg in excluded_allergens:
        if alg in full_text:
            return False
    return True


async def _fetch_themealdb_search(query: str) -> List[Dict[str, Any]]:
    cache_key = f"search:{query.lower().strip()}"
    if cache_key in _RECIPE_CACHE:
        return _RECIPE_CACHE[cache_key]

    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get(f"{THEMEALDB_BASE}/search.php", params={"s": query})
            if resp.status_code == 200:
                meals = resp.json().get("meals") or []
                normalized = [_normalize_themealdb_meal(m) for m in meals[:8]]
                _RECIPE_CACHE[cache_key] = normalized
                return normalized
    except Exception:
        pass
    return []


async def _fetch_themealdb_by_id(meal_id: str) -> Optional[Dict[str, Any]]:
    cache_key = f"lookup:{meal_id}"
    if cache_key in _RECIPE_CACHE:
        return _RECIPE_CACHE[cache_key]

    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get(f"{THEMEALDB_BASE}/lookup.php", params={"i": meal_id})
            if resp.status_code == 200:
                meals = resp.json().get("meals") or []
                if meals:
                    normalized = _normalize_themealdb_meal(meals[0])
                    _RECIPE_CACHE[cache_key] = normalized
                    return normalized
    except Exception:
        pass
    return None


def _find_local_match(meal_name: str, diet_tag: str, excluded_allergens: Set[str]) -> Optional[Dict[str, Any]]:
    target = meal_name.strip().lower()
    for r in LOCAL_CULINARY_RECIPES:
        if r["title"].lower() == target and _recipe_allowed(r, diet_tag, excluded_allergens):
            return _normalize_local_recipe(r)

    # Keyword overlap fallback
    words = {w for w in re.findall(r"[a-z]+", target) if len(w) > 3 and w not in {"with", "bowl", "salad"}}
    best_score = 0
    best_recipe = None
    for r in LOCAL_CULINARY_RECIPES:
        if not _recipe_allowed(r, diet_tag, excluded_allergens):
            continue
        r_words = set(re.findall(r"[a-z]+", r["title"].lower()))
        score = len(words & r_words)
        if score > best_score:
            best_score = score
            best_recipe = r
    return _normalize_local_recipe(best_recipe) if best_recipe else None


async def get_recipe_for_meal(
    meal_name: str,
    dietary_preference: Optional[str] = None,
    allergies: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Resolve a restriction-safe recipe for a MealPlanItem.
    Checks local exact match for Indian/custom dishes or TheMealDB via smart keyword,
    always enforcing diet and allergen restrictions.
    """
    diet_tag = normalize_dietary_preference(dietary_preference)
    excluded_allergens = parse_allergens(allergies, dietary_preference)

    # 1. If we have an exact authentic local culinary recipe for this meal plan dish, prefer it
    exact_local = next(
        (r for r in LOCAL_CULINARY_RECIPES if r["title"].lower() == meal_name.strip().lower()),
        None,
    )
    if exact_local and _recipe_allowed(exact_local, diet_tag, excluded_allergens):
        return _normalize_local_recipe(exact_local)

    # 2. Try TheMealDB with smart keyword
    keywords = [w for w in re.findall(r"[a-zA-Z]+", meal_name) if len(w) > 3 and w.lower() not in {"with", "bowl", "salad", "masala"}]
    for kw in keywords[:2]:
        ext_list = await _fetch_themealdb_search(kw)
        for ext in ext_list:
            if _recipe_allowed(ext, diet_tag, excluded_allergens):
                return ext

    # 3. Seamless local culinary fallback
    return _find_local_match(meal_name, diet_tag, excluded_allergens)


async def search_recipes_filtered(
    query: str,
    dietary_preference: Optional[str] = None,
    allergies: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Search restriction-filtered recipes across local catalog and TheMealDB."""
    diet_tag = normalize_dietary_preference(dietary_preference)
    excluded_allergens = parse_allergens(allergies, dietary_preference)
    q = (query or "").strip().lower()

    results: List[Dict[str, Any]] = []
    seen_titles: Set[str] = set()

    # 1. Local culinary catalog matches (by title, ingredients, or target_nutrients)
    for r in LOCAL_CULINARY_RECIPES:
        if not _recipe_allowed(r, diet_tag, excluded_allergens):
            continue
        ing_blob = " ".join(i["name"].lower() for i in r["ingredients"])
        nut_blob = " ".join(r.get("target_nutrients", []))
        if not q or q in r["title"].lower() or q in ing_blob or q in nut_blob:
            norm = _normalize_local_recipe(r)
            results.append(norm)
            seen_titles.add(norm["title"].lower())

    # 2. TheMealDB external API results (strictly filtered)
    if q:
        ext_meals = await _fetch_themealdb_search(q)
        for ext in ext_meals:
            if ext["title"].lower() not in seen_titles and _recipe_allowed(ext, diet_tag, excluded_allergens):
                results.append(ext)
                seen_titles.add(ext["title"].lower())

    return results
