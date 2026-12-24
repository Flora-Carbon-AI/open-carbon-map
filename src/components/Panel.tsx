"use client";

import { useEffect, useMemo, useRef, useState, type Dispatch, type SetStateAction } from "react";
import {
  compact,
  day,
  fmt,
  PRECISION_LABEL,
  PROJECT_TYPES,
  TYPE_COLOR,
  TYPE_LABEL,
  type Filters,
  type ProjectFeature,
  type ProjectsData,
  type ProjectType,
} from "@/lib/projects";
import { statesOf, type View } from "./OpenCarbonMap";
import MapIcon from "./MapIcon";

interface Props {
  data: ProjectsData | null;
  error: string | null;
  filters: Filters;
  setFilters: Dispatch<SetStateAction<Filters>>;
  visible: ProjectFeature[];
  view: View;
  setView: (v: View) => void;
  byId: Map<string, ProjectFeature>;
  openProject: (id: string) => void;
  mode: "filters" | "records";
  setMode: (mode: "filters" | "records") => void;
}

const PAGE_SIZE = 50;

function Dot({ type, size = 10 }: { type: ProjectType; size?: number }) {
  return (
    <span
      aria-hidden
      className="inline-block shrink-0 rounded-full"
      style={{ width: size, height: size, background: TYPE_COLOR[type] }}
    />
  );
}

function ProjectRow({ f, onOpen }: { f: ProjectFeature; onOpen: (id: string) => void }) {
  const p = f.properties;
  return (
    <li>
      <button
        onClick={() => onOpen(p.id)}
        className="om-row"
      >
        <span className="mt-1.5">
          <Dot type={p.type} size={8} />
        </span>
        <span className="min-w-0">
          <span className="block line-clamp-2 text-[13px] font-semibold leading-snug text-[var(--text)]">{p.name}</span>
          <span className="mt-1 block truncate text-[11px] text-[var(--muted)]">
            {p.registry} · {p.id}
            {p.country ? ` · ${[p.precision === "region_text" ? p.state : null, p.country].filter(Boolean).join(", ")}` : ""}
          </span>
        </span>
        <span aria-hidden="true" className="text-[var(--muted)]">›</span>
      </button>
    </li>
  );
}

function ProjectList({ items, onOpen }: { items: ProjectFeature[]; onOpen: (id: string) => void }) {
  const [shown, setShown] = useState(PAGE_SIZE);
  if (!items.length) return <p className="py-3 text-sm text-[var(--muted)]">No matching projects. Change the search or reset filters.</p>;
  return (
    <>
      <ul className="om-row-list">
        {items.slice(0, shown).map((f) => (
          <ProjectRow key={f.properties.id} f={f} onOpen={onOpen} />
        ))}
      </ul>
      {items.length > shown && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--line)] pt-3">
          <p className="text-xs text-[var(--muted)]">Showing {fmt(shown)} of {fmt(items.length)}</p>
          <button className="om-header-button h-[34px]" onClick={() => setShown(n => n + PAGE_SIZE)}>Show more</button>
        </div>
      )}
    </>
  );
}

function BackButton({ onClick, label = "All projects" }: { onClick: () => void; label?: string }) {
  return (
    <button onClick={onClick} className="om-header-button om-btn-ghost mb-3 -ml-2">
      <span aria-hidden="true">←</span> {label}
    </button>
  );
}

function Field({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="om-field">
      <dt>{label}</dt>
      <dd>{value || "–"}</dd>
    </div>
  );
}

function ProjectDetail({ f, onBack, backLabel }: { f: ProjectFeature; onBack: () => void; backLabel?: string }) {
  const p = f.properties;
  return (
    <div>
      <BackButton onClick={onBack} label={backLabel} />
      <span className="om-type-pill mb-2">
        <Dot type={p.type} size={8} />
        {TYPE_LABEL[p.type]}
      </span>
      <h2 className="text-xl font-semibold leading-snug tracking-tight">{p.name}</h2>
      <p className="mt-1 text-sm text-[var(--muted)]">
        {p.registry} · {p.id}
      </p>
      <dl className="om-field-grid mt-4">
        <Field label="Country" value={p.country} />
        {p.state && <Field label={statesOf(p).length > 1 ? "States" : "State"} value={p.state} />}
        {p.district && <Field label="District" value={p.district} />}
        <Field label="Status" value={p.status ? p.status[0].toUpperCase() + p.status.slice(1) : null} />
        <Field label="Credits issued" value={fmt(p.issued)} />
        <Field label="Credits retired" value={fmt(p.retired)} />
        {p.yearly && <Field label="Expected a year" value={`${fmt(p.yearly)} t`} />}
        <Field label="Developer" value={p.developer} />
        <Field label={p.registered ? "Registered" : "Listed"} value={day(p.registered ?? p.listed)} />
        <div className="col-span-2">
          <Field label="Kind of project" value={p.source_type} />
        </div>
        {p.methodology && <div className="col-span-2"><Field label="Methodology" value={p.methodology} /></div>}
      </dl>
      <p className="om-note mt-3">
        {PRECISION_LABEL[p.precision]}
        {p.as_of && ` Record as of ${day(p.as_of)}.`}
      </p>
      {p.url && (
        <a
          href={p.url}
          target="_blank"
          rel="noopener noreferrer"
          className="om-header-button om-btn-ink mt-4"
        >
          Open on {p.registry} <span aria-hidden="true">↗</span>
        </a>
      )}
    </div>
  );
}

export default function Panel(props: Props) {
  const { data, error, filters, setFilters, visible, view, setView, byId, openProject, mode, setMode } = props;
  const search = useRef<HTMLInputElement>(null);
  const viewport = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if (event.key !== "/" || event.altKey || event.ctrlKey || event.metaKey || document.querySelector("dialog[open]")) return;
      const target = event.target;
      if (target instanceof HTMLElement && (target.matches("input, select, textarea") || target.isContentEditable)) return;
      event.preventDefault();
      search.current?.focus();
    }
    document.addEventListener("keydown", shortcut);
    return () => document.removeEventListener("keydown", shortcut);
  }, []);
  useEffect(() => { if (viewport.current) viewport.current.scrollTop = 0; }, [mode, view, filters]);

  const typeCounts = useMemo(() => {
    const c: Partial<Record<ProjectType, number>> = {};
    for (const f of data?.features ?? []) c[f.properties.type] = (c[f.properties.type] ?? 0) + 1;
    return c;
  }, [data]);

  const registries = useMemo(
    () => Object.entries(data?.metadata.registries ?? {}).sort((a, b) => b[1] - a[1]),
    [data],
  );

  const toggleType = (t: ProjectType) =>
    setFilters((f) => {
      const types = new Set(f.types);
      if (types.has(t)) types.delete(t);
      else types.add(t);
      return { ...f, types };
    });
  const onlyType = (t: ProjectType) => setFilters((f) => ({ ...f, types: new Set([t]) }));
  const allTypes = () => setFilters((f) => ({ ...f, types: new Set(PROJECT_TYPES) }));
  const toggleRegistry = (r: string) =>
    setFilters((f) => {
      const regs = new Set(f.registries);
      if (regs.has(r)) regs.delete(r);
      else regs.add(r);
      return { ...f, registries: regs };
    });

  const counts = useMemo(() => {
    const result = { derived_boundary: 0, region_text: 0, country_only: 0, none: 0 };
    for (const f of visible) result[f.geometry ? f.properties.precision : "none"] += 1;
    return result;
  }, [visible]);
  const listKey = JSON.stringify([filters.query, [...filters.types], [...filters.registries]]);
  const resetFilters = () => setFilters({ types: new Set(PROJECT_TYPES), registries: new Set(registries.map(([r]) => r)), query: "" });
  const filtered = filters.types.size !== PROJECT_TYPES.length || filters.registries.size !== registries.length || Boolean(filters.query);
  const showingRecords = mode === "records";

  let body: React.ReactNode;
  if (error) {
    body = <p role="alert" className="text-sm text-[var(--danger)]">Couldn&apos;t load the project data ({error}).</p>;
  } else if (!data) {
    body = <p role="status" className="text-sm text-[var(--muted)]">Loading projects…</p>;
  } else if (view.kind === "project" && byId.get(view.id)) {
    body = (
      <ProjectDetail
        f={byId.get(view.id)!}
        backLabel={view.from?.state ?? view.from?.country}
        onBack={() => setView(view.from ? { kind: "area", ...view.from } : { kind: "browse" })}
      />
    );
  } else if (view.kind === "area") {
    const { country, state } = view;
    const inside = visible
      .filter((f) => f.properties.country === country && (!state || f.properties.state === state))
      .sort((a, b) => (b.properties.issued ?? 0) - (a.properties.issued ?? 0));
    body = (
      <div>
        <BackButton label={state ? country : undefined} onClick={() => setView(state ? { kind: "area", country } : { kind: "browse" })} />
        <h2 className="text-xl font-semibold tracking-tight">{state ?? country}</h2>
        <p className="mb-3 mt-1 text-sm text-[var(--muted)]">
          {fmt(inside.length)} projects {state ? `in ${country} name this place` : "match your filters"}, most credits issued first.
        </p>
        <ProjectList key={country + (state ?? "") + listKey} items={inside} onOpen={openProject} />
      </div>
    );
  } else if (showingRecords) {
    body = (
      <section aria-label="Project records">
        <h2 className="om-overline mb-2 px-1">{fmt(visible.length)} matching records</h2>
        <ProjectList key={listKey} items={visible} onOpen={openProject} />
      </section>
    );
  } else {
    body = (
      <div className="space-y-5">
            <section>
              <div className="mb-2 flex items-baseline justify-between">
                <h3 className="om-section-title">Project type</h3>
                {filters.types.size < PROJECT_TYPES.length && (
                  <button onClick={allTypes} className="om-header-button om-btn-ghost h-7 px-2.5 text-xs">
                    Show all
                  </button>
                )}
              </div>
              <ul className="space-y-0.5">
                {PROJECT_TYPES.filter((t) => typeCounts[t]).map((t) => {
                  const on = filters.types.has(t);
                  return (
                    <li key={t} className="group flex items-center">
                      <button
                        onClick={() => toggleType(t)}
                        aria-pressed={on}
                        className={`om-type-row ${on ? "text-[var(--text)]" : "text-[var(--muted)] line-through decoration-[var(--line-strong)]"}`}
                      >
                        <span className={on ? "" : "opacity-30"}>
                          <Dot type={t} />
                        </span>
                        <span className="flex-1">{TYPE_LABEL[t]}</span>
                        <span className="om-count-chip">{fmt(typeCounts[t])}</span>
                      </button>
                      <button
                        onClick={() => onlyType(t)}
                        aria-label={`Only ${TYPE_LABEL[t]}`}
                        className="om-only"
                      >
                        only
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>

            <section>
              <h3 className="om-section-title mb-2.5">Registry</h3>
              <div className="flex flex-wrap gap-2">
                {registries.map(([r, n]) => {
                  const on = filters.registries.has(r);
                  return (
                    <button
                      key={r}
                      onClick={() => toggleRegistry(r)}
                      aria-pressed={on}
                      className="om-chip"
                    >
                      {r} <small>{compact(n)}</small>
                    </button>
                  );
                })}
              </div>
            </section>

      </div>
    );
  }

  return (
    <aside className="om-rail om-pane" aria-label="Project explorer">
      <div className="px-4 pt-4 md:px-5 md:pt-5">
        <div className="om-tiles">
          <div className="om-tile om-tile-wide om-sky">
            <div>
              <p className="om-tile-label">Project records</p>
              <p className="om-tile-value om-count" aria-live="polite">{data ? fmt(visible.length) : "–"}</p>
            </div>
            {data && filtered && <p className="om-tile-label">of {fmt(data.features.length)}</p>}
          </div>
          <div className="om-tile om-mint max-md:hidden">
            <p className="om-tile-label">Mapped</p>
            <p className="om-tile-value">{data ? fmt(counts.derived_boundary) : "–"}</p>
          </div>
          <div className="om-tile om-lemon max-md:hidden">
            <p className="om-tile-label">By state</p>
            <p className="om-tile-value">{data ? fmt(counts.region_text) : "–"}</p>
          </div>
        </div>
        {data && (
          <p className="mt-2 px-1 text-[12px] text-[var(--muted)]">
            <span className="md:hidden">{fmt(counts.derived_boundary)} mapped · {fmt(counts.region_text)} by state · </span>{fmt(counts.country_only)} known by country only, {fmt(counts.none)} not placed
          </p>
        )}
      </div>
      <div className="px-4 pt-3 md:px-5">
        <label className="om-input">
          <MapIcon kind="search" />
          <input
            ref={search}
            aria-label="Search name, ID, country, state or developer"
            type="search"
            value={filters.query}
            onChange={(e) => {
              setFilters((f) => ({ ...f, query: e.target.value }));
              if (e.target.value.trim()) setMode("records");
              if (view.kind !== "browse") setView({ kind: "browse" });
            }}
            placeholder="Search projects, states or countries"
            className="min-h-9 w-full min-w-0 bg-transparent text-[16px] text-[var(--text)] outline-none placeholder:text-[var(--muted)] focus-visible:outline-none md:text-sm"
          />
          <kbd className="om-kbd hidden md:block">/</kbd>
        </label>
        <div className="mt-3 flex items-center justify-between gap-2 border-b border-[var(--line)] pb-3">
          <div className="om-seg" role="group" aria-label="Explorer view" data-i={showingRecords || view.kind !== "browse" ? 1 : 0}>
            <span className="om-seg-thumb" aria-hidden="true" />
            <button className="om-tab" aria-pressed={!showingRecords && view.kind === "browse"} onClick={() => {
              setMode("filters");
              setView({ kind: "browse" });
            }}>Filters</button>
            <button className="om-tab" aria-pressed={showingRecords || view.kind !== "browse"} onClick={() => {
              setMode("records");
              setView({ kind: "browse" });
            }}>Records</button>
          </div>
          {data && filtered && (
            <button className="om-header-button om-btn-ghost" onClick={resetFilters}>Reset filters</button>
          )}
        </div>
      </div>
      <div ref={viewport} className="panel-scroll flex-1 overflow-y-auto overscroll-contain px-3 py-3 md:px-4 md:py-4">{body}</div>
    </aside>
  );
}
