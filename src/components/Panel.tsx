"use client";

import { useEffect, useMemo, useRef, useState, type Dispatch, type SetStateAction } from "react";
import {
  compact,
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
import type { View } from "./OpenCarbonMap";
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
            {p.country ? ` · ${p.country}` : ""}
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
          <button className="om-header-button" onClick={() => setShown(n => n + PAGE_SIZE)}>Show more</button>
        </div>
      )}
    </>
  );
}

function BackButton({ onClick, label = "All projects" }: { onClick: () => void; label?: string }) {
  return (
    <button onClick={onClick} className="mb-3 text-sm font-medium text-[var(--accent)] hover:underline">
      ← {label}
    </button>
  );
}

function Field({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <dt className="text-[11px] font-medium uppercase tracking-wide text-[var(--muted)]">{label}</dt>
      <dd className="mt-0.5 text-sm text-[var(--text)]">{value || "–"}</dd>
    </div>
  );
}

function ProjectDetail({ f, onBack, backLabel }: { f: ProjectFeature; onBack: () => void; backLabel?: string }) {
  const p = f.properties;
  return (
    <div>
      <BackButton onClick={onBack} label={backLabel} />
      <div className="mb-1 flex items-center gap-2 text-xs font-medium text-[var(--text-2)]">
        <Dot type={p.type} />
        {TYPE_LABEL[p.type]}
      </div>
      <h2 className="text-lg font-semibold leading-snug">{p.name}</h2>
      <p className="mt-1 text-sm text-[var(--muted)]">
        {p.registry} · {p.id}
      </p>
      <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3">
        <Field label="Country" value={p.country} />
        <Field label="Status" value={p.status ? p.status[0].toUpperCase() + p.status.slice(1) : null} />
        <Field label="Credits issued" value={fmt(p.issued)} />
        <Field label="Credits retired" value={fmt(p.retired)} />
        <Field label="Developer" value={p.developer} />
        <Field label="Listed" value={p.listed} />
        <div className="col-span-2">
          <Field label="Registry type" value={p.source_type} />
        </div>
      </dl>
      <p className="mt-4 rounded-lg bg-[var(--surface)] px-3 py-2 text-xs leading-relaxed text-[var(--text-2)]">
        {PRECISION_LABEL[p.precision]}
      </p>
      {p.url && (
        <a
          href={p.url}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-4 inline-flex items-center rounded-[var(--radius-control)] border border-[var(--line-strong)] px-3 py-2 text-sm font-medium hover:bg-[var(--surface)]"
        >
          Open on {p.registry} ↗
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
    const result = { derived_boundary: 0, country_only: 0, none: 0 };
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
        backLabel={view.fromCountry}
        onBack={() => {
          const country = view.fromCountry;
          setView(country ? { kind: "country", country } : { kind: "browse" });
        }}
      />
    );
  } else if (view.kind === "country") {
    const inCountry = visible
      .filter((f) => f.properties.country === view.country)
      .sort((a, b) => (b.properties.issued ?? 0) - (a.properties.issued ?? 0));
    body = (
      <div>
        <BackButton onClick={() => setView({ kind: "browse" })} />
        <h2 className="text-lg font-semibold">{view.country}</h2>
        <p className="mb-3 mt-1 text-sm text-[var(--muted)]">
          {fmt(inCountry.length)} projects match your filters, most credits issued first.
        </p>
        <ProjectList key={view.country + listKey} items={inCountry} onOpen={openProject} />
      </div>
    );
  } else if (showingRecords) {
    body = (
      <section aria-label="Project records">
        <h2 className="om-overline mb-2">{fmt(visible.length)} matching records</h2>
        <ProjectList key={listKey} items={visible} onOpen={openProject} />
      </section>
    );
  } else {
    body = (
      <div className="space-y-5">
            <section>
              <div className="mb-2 flex items-baseline justify-between">
                <h3 className="om-overline">Project type</h3>
                {filters.types.size < PROJECT_TYPES.length && (
                  <button onClick={allTypes} className="text-xs font-medium text-[var(--accent)] hover:underline">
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
                        className={`flex flex-1 items-center gap-2.5 rounded-lg px-2 py-1.5 text-left text-[13px] hover:bg-[var(--surface)] ${on ? "text-[var(--text)]" : "text-[var(--muted)] line-through decoration-[var(--line-strong)]"}`}
                      >
                        <span className={on ? "" : "opacity-30"}>
                          <Dot type={t} />
                        </span>
                        <span className="flex-1">{TYPE_LABEL[t]}</span>
                        <span className="tabular-nums text-xs text-[var(--muted)]">{fmt(typeCounts[t])}</span>
                      </button>
                      <button
                        onClick={() => onlyType(t)}
                        aria-label={`Only ${TYPE_LABEL[t]}`}
                        className="ml-1 rounded px-1.5 py-2 text-[11px] text-[var(--muted)] hover:bg-[var(--surface)] hover:text-[var(--accent)]"
                      >
                        only
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>

            <section>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-[var(--muted)]">Registry</h3>
              <div className="flex flex-wrap gap-1.5">
                {registries.map(([r, n]) => {
                  const on = filters.registries.has(r);
                  return (
                    <button
                      key={r}
                      onClick={() => toggleRegistry(r)}
                      aria-pressed={on}
                      className={`rounded-[var(--radius-control)] border px-2.5 py-1.5 text-xs ${on ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent)]" : "border-[var(--line-strong)] text-[var(--muted)]"}`}
                    >
                      {r} <span className="tabular-nums opacity-70">{compact(n)}</span>
                    </button>
                  );
                })}
              </div>
            </section>

      </div>
    );
  }

  return (
    <aside className="om-rail" aria-label="Project explorer">
      <div className="border-b border-[var(--line)] px-4 py-2.5 md:px-5 md:py-4">
        <div className="flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
          <p className="om-count" aria-live="polite">{data ? fmt(visible.length) : "–"}</p>
          <p className="text-sm font-semibold text-[var(--text-2)]">project records</p>
        </div>
        {data && (
          <p className="mt-1 text-[11px] leading-relaxed text-[var(--muted)]">
            {fmt(counts.derived_boundary)} mapped <span aria-hidden="true">·</span> {fmt(counts.country_only)} country only <span aria-hidden="true">·</span> {fmt(counts.none)} unplaced
          </p>
        )}
      </div>
      <div className="px-4 pt-2.5 md:px-5 md:pt-3">
        <label className="om-card flex items-center gap-2 px-2.5 text-[var(--muted)] focus-within:border-[var(--accent)]">
          <MapIcon kind="search" />
          <input
            ref={search}
            aria-label="Search name, ID, country or developer"
            type="search"
            value={filters.query}
            onChange={(e) => {
              setFilters((f) => ({ ...f, query: e.target.value }));
              if (e.target.value.trim()) setMode("records");
              if (view.kind !== "browse") setView({ kind: "browse" });
            }}
            placeholder="Search projects or countries"
            className="min-h-9 w-full min-w-0 bg-transparent text-[16px] text-[var(--text)] outline-none placeholder:text-[var(--muted)] focus-visible:outline-none md:text-sm"
          />
          <kbd className="hidden rounded border border-[var(--line)] px-1.5 font-mono text-[11px] md:block">/</kbd>
        </label>
        <div className="mt-1.5 flex min-h-9 items-stretch justify-between border-b border-[var(--line)]">
          <div className="flex" role="group" aria-label="Explorer view">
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
            <button className="px-2 text-xs font-semibold text-[var(--accent)] hover:underline" onClick={resetFilters}>Reset filters</button>
          )}
        </div>
      </div>
      <div ref={viewport} className="panel-scroll flex-1 overflow-y-auto overscroll-contain px-4 py-3 md:px-5 md:py-4">{body}</div>
    </aside>
  );
}
