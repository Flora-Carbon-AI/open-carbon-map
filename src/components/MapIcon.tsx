export function FloraLogo() {
  return (
    <svg viewBox="0 0 48 46" fill="currentColor" aria-hidden="true">
      <path d="M25.946 44.938c-.664.845-2.021.375-2.021-.698V33.937a2.26 2.26 0 0 0-2.262-2.262H10.287c-.92 0-1.456-1.04-.92-1.788l7.48-10.471c1.07-1.497 0-3.578-1.842-3.578H1.237c-.92 0-1.456-1.04-.92-1.788L10.013.474c.214-.297.556-.474.92-.474h28.894c.92 0 1.456 1.04.92 1.788l-7.48 10.471c-1.07 1.498 0 3.579 1.842 3.579h11.377c.943 0 1.473 1.088.89 1.83L25.947 44.94z" />
    </svg>
  );
}

export default function MapIcon({ kind }: { kind: "theme" | "sources" | "brand" | "search" | "frame" }) {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {kind === "theme" && <><circle cx="12" cy="12" r="4" /><path d="M12 2.5v2m0 15v2m9.5-9.5h-2m-15 0h-2m3-6.5 1.5 1.5m10 10 1.5 1.5m-13 0L7 17M17 7l1.5-1.5" /></>}
      {kind === "sources" && <><rect x="5" y="3" width="14" height="18" rx="2" /><path d="M9 8h6M9 12h6m-6 4h4" /></>}
      {kind === "brand" && <><circle cx="12" cy="12" r="9" /><path d="M3.4 9.2c7.9 2.4 9.7-5.5 16.4-2.4M3 13c9.2 3.6 10.8-5.7 17.9-2.1M5 17c7.7 2.3 10.1-5.2 15.1-2.5" /></>}
      {kind === "search" && <><circle cx="10.5" cy="10.5" r="6" /><path d="m15 15 4.5 4.5" /></>}
      {kind === "frame" && <path d="M9 4H4v5m11-5h5v5M4 15v5h5m11-5v5h-5" />}
    </svg>
  );
}
