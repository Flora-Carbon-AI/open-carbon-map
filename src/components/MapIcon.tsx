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
