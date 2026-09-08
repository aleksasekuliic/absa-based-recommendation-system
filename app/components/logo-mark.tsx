/**
 * The Ace spade, drawn as two shapes instead of the single compound path in
 * public/logo.svg so the body and the root can be animated apart:
 *   1. the body wipes in from the crown down to the root,
 *   2. the root drops out of the body,
 *   3. a shine sweeps across the finished mark.
 * The seam at y=78 is interior to the original outline, so the mark is identical.
 */
const BODY =
  "M40 0C40 0 0 40 0 61C0 77 16 85 26 78L54 78C64 85 80 77 80 61C80 40 40 0 40 0ZM40 25L57 69H23L40 25Z";
const ROOT = "M26 78L19 107H61L54 78H26Z";

const LogoMark = ({ className = "" }: { className?: string }) => (
  <svg
    viewBox="0 0 80 107"
    fill="currentColor"
    aria-hidden
    className={className}
  >
    <defs>
      <clipPath id="ace-mark">
        <path d={BODY} clipRule="evenodd" />
        <path d={ROOT} />
      </clipPath>
      <linearGradient id="ace-shine" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stopColor="#fff" stopOpacity="0" />
        <stop offset="0.5" stopColor="#fff" stopOpacity="0.85" />
        <stop offset="1" stopColor="#fff" stopOpacity="0" />
      </linearGradient>
    </defs>

    <path d={BODY} fillRule="evenodd" className="ace-body" />
    <path d={ROOT} className="ace-root" />

    <g clipPath="url(#ace-mark)">
      <rect
        className="ace-shine"
        x="-60"
        y="-30"
        width="46"
        height="180"
        fill="url(#ace-shine)"
      />
    </g>
  </svg>
);

export default LogoMark;
