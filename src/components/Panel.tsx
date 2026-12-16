"use client";

import { useMemo, type Dispatch, type SetStateAction } from "react";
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
}

const LIST_LIMIT = 200;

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
        className="flex w-full items-start gap-2.5 rounded-lg px-2 py-2 text-left hover:bg-[var(--surface)]"
      >
        <span className="mt-1.5">
          <Dot type={p.type} size={8} />
        </span>
        <span className="min-w-0">
          <span className="block truncate text-[13px] font-medium text-[var(--text)]">{p.name}</span>
          <span className="block truncate text-xs text-[var(--muted)]">
            {p.registry} · {p.id}
            {p.country ? ` · ${p.country}` : ""}
          </span>
        </span>
      </button>
    </li>
  );
}

function ProjectList({ items, onOpen }: { items: ProjectFeature[]; onOpen: (id: string) => void }) {
  if (!items.length) return <p className="px-2 py-3 text-sm text-[var(--muted)]">No projects match.</p>;
  return (
    <>
      <ul className="space-y-0.5">
        {items.slice(0, LIST_LIMIT).map((f) => (
          <ProjectRow key={f.properties.id} f={f} onOpen={onOpen} />
        ))}
      </ul>
      {items.length > LIST_LIMIT && (
        <p className="px-2 pt-2 text-xs text-[var(--muted)]">
          Showing {LIST_LIMIT} of {fmt(items.length)}. Search or filter to narrow it down.
        </p>
      )}
    </>
  );
}

function BackButton({ onClick }: { onClick: () => void }) {
  return (
    <button onClick={onClick} className="mb-3 text-sm font-medium text-[var(--accent)] hover:underline">
      ← All projects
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

function ProjectDetail({ f, onBack }: { f: ProjectFeature; onBack: () => void }) {
  const p = f.properties;
  return (
    <div>
      <BackButton onClick={onBack} />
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
  const { data, error, filters, setFilters, visible, view, setView, byId, openProject } = props;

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

  const mapped = visible.filter((f) => f.properties.precision === "derived_boundary").length;

  let body: React.ReactNode;
  if (error) {
    body = <p className="text-sm text-red-700">Couldn&apos;t load the project data ({error}).</p>;
  } else if (!data) {
    body = <p className="text-sm text-[var(--muted)]">Loading projects…</p>;
  } else if (view.kind === "project" && byId.get(view.id)) {
    body = <ProjectDetail f={byId.get(view.id)!} onBack={() => setView({ kind: "browse" })} />;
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
        <ProjectList items={inCountry} onOpen={openProject} />
      </div>
    );
  } else {
    body = (
      <div className="space-y-5">
        <div className="relative">
          <input
            type="search"
            value={filters.query}
            onChange={(e) => setFilters((f) => ({ ...f, query: e.target.value }))}
            placeholder="Search name, ID, country or developer"
            className="w-full rounded-[var(--radius-control)] border border-[var(--line-strong)] bg-white px-3 py-2 text-sm outline-none placeholder:text-[var(--muted)] focus:border-[var(--accent)] focus:ring-2 focus:ring-[var(--accent-soft)]"
          />
        </div>

        {filters.query.trim() ? (
          <section>
            <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-[var(--muted)]">
              {fmt(visible.length)} results
            </h3>
            <ProjectList items={visible} onOpen={openProject} />
          </section>
        ) : (
          <>
            <section>
              <div className="mb-2 flex items-baseline justify-between">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--muted)]">Project type</h3>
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
                        className="ml-1 rounded px-1.5 py-1 text-[11px] text-[var(--muted)] opacity-0 hover:text-[var(--accent)] group-hover:opacity-100 focus:opacity-100"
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
                      className={`rounded-full border px-2.5 py-1 text-xs ${on ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent)]" : "border-[var(--line-strong)] text-[var(--muted)]"}`}
                    >
                      {r} <span className="tabular-nums opacity-70">{compact(n)}</span>
                    </button>
                  );
                })}
              </div>
            </section>

            <section>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-[var(--muted)]">On the map</h3>
              <ul className="space-y-2 text-xs text-[var(--text-2)]">
                <li className="flex items-center gap-2.5">
                  <span className="inline-block h-2.5 w-2.5 rounded-full border-2 border-white bg-[var(--accent)] shadow-[0_0_0_1px_var(--line-strong)]" />
                  Project with a mapped boundary (shown from zoom 3)
                </li>
                <li className="flex items-center gap-2.5">
                  <span className="inline-flex h-5 w-5 items-center justify-center rounded-full border-[1.5px] border-[#9aa39d] bg-white text-[9px] font-semibold text-[var(--text-2)]">
                    12
                  </span>
                  Projects known only by country
                </li>
              </ul>
            </section>
          </>
        )}
      </div>
    );
  }

  return (
    <aside className="absolute inset-x-2 bottom-2 z-10 flex max-h-[52dvh] flex-col overflow-hidden rounded-[var(--radius-panel)] border border-[var(--line)] bg-white/95 shadow-[0_8px_30px_rgb(28_35_33_/_0.10)] backdrop-blur md:inset-x-auto md:bottom-auto md:left-4 md:top-4 md:max-h-[calc(100dvh-2rem)] md:w-[360px]">
      <header className="border-b border-[var(--line)] px-5 pb-4 pt-5">
        <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[var(--accent)]">Flora Carbon AI</p>
        <h1 className="mt-1 text-xl font-semibold tracking-tight">Open Carbon Map</h1>
        {data && (
          <p className="mt-1.5 text-[13px] leading-relaxed text-[var(--text-2)]">
            <span className="font-semibold text-[var(--text)]">{fmt(visible.length)}</span> carbon projects from{" "}
            {registries.length} registries, <span className="font-semibold text-[var(--text)]">{fmt(mapped)}</span>{" "}
            with mapped boundaries.
          </p>
        )}
      </header>
      <div className="panel-scroll flex-1 overflow-y-auto px-3 py-4 [&>*]:px-2">{body}</div>
      <footer className="border-t border-[var(--line)] px-5 py-3 text-[11px] leading-relaxed text-[var(--muted)]">
        Open data only: CarbonPlan OffsetsDB
        {data ? ` (${data.metadata.offsetsdb_date})` : ""}, Karnik et al. 2024 boundaries (CC BY 4.0) and Natural
        Earth. Registry pages hold the full record.
      </footer>
    </aside>
  );
}
