import { useState, useRef, useEffect, useId } from 'react';

export default function InfoTooltip({ text, title = 'More information', align = 'center' }) {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef(null);
  const tooltipId = useId();

  useEffect(() => {
    if (!open) return;

    function handleOutside(e) {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) {
        setOpen(false);
      }
    }
    function handleKey(e) {
      if (e.key === 'Escape') {
        setOpen(false);
      }
    }

    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('touchstart', handleOutside);
    document.addEventListener('keydown', handleKey);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('touchstart', handleOutside);
      document.removeEventListener('keydown', handleKey);
    };
  }, [open]);

  if (!text) return null;

  return (
    <span
      ref={wrapRef}
      className={`nw-tooltip-wrap nw-tooltip-wrap--${align}`}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        className="nw-tooltip-trigger"
        aria-label={title}
        aria-expanded={open}
        aria-describedby={open ? tooltipId : undefined}
        onClick={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setOpen((v) => !v);
        }}
        onFocus={() => setOpen(true)}
        onBlur={(e) => {
          if (wrapRef.current && !wrapRef.current.contains(e.relatedTarget)) {
            setOpen(false);
          }
        }}
      >
        i
      </button>
      {open && (
        <span id={tooltipId} role="tooltip" className="nw-tooltip-bubble">
          {text}
        </span>
      )}
    </span>
  );
}
