/** Project types follow Carbon Intel's project directory, so both tools speak the same language. */
export const PROJECT_TYPES = [
  "afforestation_reforestation",
  "redd_avoided_deforestation",
  "improved_forest_management",
  "agroforestry_agriculture",
  "soil_carbon_grassland",
  "wetland_blue_carbon",
  "renewable_energy",
  "energy_efficiency_cookstoves",
  "waste_methane",
  "industrial_gases_process",
  "transport",
  "biochar",
  "enhanced_weathering",
  "direct_air_capture_storage",
  "other",
] as const;

export type ProjectType = (typeof PROJECT_TYPES)[number];

export const TYPE_LABEL: Record<ProjectType, string> = {
  afforestation_reforestation: "Afforestation & reforestation",
  redd_avoided_deforestation: "REDD+ & avoided deforestation",
  improved_forest_management: "Improved forest management",
  agroforestry_agriculture: "Agroforestry & agriculture",
  soil_carbon_grassland: "Soil carbon & grassland",
  wetland_blue_carbon: "Wetlands & blue carbon",
  renewable_energy: "Renewable energy",
  energy_efficiency_cookstoves: "Cookstoves & energy efficiency",
  waste_methane: "Waste & methane",
  industrial_gases_process: "Industrial gases & processes",
  transport: "Transport",
  biochar: "Biochar",
  enhanced_weathering: "Enhanced weathering",
  direct_air_capture_storage: "Direct air capture & storage",
  other: "Other",
};

/** Muted, distinguishable hues that sit well on a light basemap. Nature types are greens and blues. */
export const TYPE_COLOR: Record<ProjectType, string> = {
  afforestation_reforestation: "#2f9e5b",
  redd_avoided_deforestation: "#1f6f43",
  improved_forest_management: "#5e8c31",
  agroforestry_agriculture: "#a3b32b",
  soil_carbon_grassland: "#b8892f",
  wetland_blue_carbon: "#1f8fb3",
  renewable_energy: "#e0a526",
  energy_efficiency_cookstoves: "#e0703a",
  waste_methane: "#8a6d5a",
  industrial_gases_process: "#7a7f8c",
  transport: "#5b6fd6",
  biochar: "#3d3d3d",
  enhanced_weathering: "#8e63c7",
  direct_air_capture_storage: "#c2508a",
  other: "#a0a4ab",
};

export type Precision = "derived_boundary" | "region_text" | "country_only" | "none";

export const PRECISION_LABEL: Record<Precision, string> = {
  derived_boundary: "Mapped boundary (Renoster, CC BY 4.0). Point shows its centre.",
  region_text: "Known by state or district, from the project's own record. Drawn at that area's centre, not the exact site.",
  country_only: "Country only. This record contributes to a country count, not a project location.",
  none: "No location in open data.",
};

export interface ProjectProps {
  id: string;
  name: string;
  registry: string;
  type: ProjectType;
  source_type?: string;
  status?: string;
  country?: string;
  iso2?: string;
  /** One or more states, comma separated, when the record names them. */
  state?: string;
  district?: string;
  developer?: string;
  methodology?: string;
  issued?: number;
  retired?: number;
  /** Tonnes the developer expects to cut or remove in a year, as the registry lists it. */
  yearly?: number;
  url?: string;
  listed?: string;
  registered?: string;
  precision: Precision;
  /** The project's id in the boundary tiles, which keep the older id style (GLD123, ACR425). */
  boundary_id?: string;
  /** The date this record's source runs to. */
  as_of?: string;
}

export interface ProjectFeature {
  type: "Feature";
  geometry: { type: "Point"; coordinates: [number, number] } | null;
  properties: ProjectProps;
}

export interface ProjectsData {
  type: "FeatureCollection";
  metadata: {
    release: string;
    data_through: string;
    citation: string;
    as_of: Record<string, string>;
    /** Where each country's circle sits. */
    country_centres: Record<string, [number, number]>;
    projects: number;
    with_boundary: number;
    with_region: number;
    country_only: number;
    unplaced: number;
    types: Record<string, number>;
    registries: Record<string, number>;
  };
  features: ProjectFeature[];
}

export interface Filters {
  types: Set<ProjectType>;
  registries: Set<string>;
  query: string;
}

export function matches(p: ProjectProps, f: Filters): boolean {
  if (!f.types.has(p.type)) return false;
  if (!f.registries.has(p.registry)) return false;
  const q = f.query.trim().toLowerCase();
  if (!q) return true;
  // "vcs 3668", "GLD13193" and "ACR425" find VCS3668, GS13193 and ACR0425.
  const id = q.match(/^([a-z]+)[\s-]*0*(\d+)$/);
  if (id && sameId(p.id, id[1] === "gld" ? "gs" : id[1], id[2])) return true;
  // Every word has to be there, in any field: "solar Rajasthan" finds solar projects whose record names Rajasthan.
  const own = [p.name, p.id, p.country, p.state, p.district, p.developer].filter(Boolean).join(" ").toLowerCase();
  return q.split(/[\s,]+/).every((word) => own.includes(word));
}

function sameId(id: string, prefix: string, digits: string): boolean {
  const own = id.toLowerCase().match(/^([a-z]+)0*(\d+)$/);
  return own?.[1] === prefix && own[2] === digits;
}

/** "2026-10-31" -> "Oct 31, 2026", in the same words for every reader. */
export const day = (iso: string | undefined) =>
  iso
    ? new Intl.DateTimeFormat("en", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`))
    : undefined;

const nf = new Intl.NumberFormat("en");
export const fmt = (n: number | undefined) => (n == null ? "–" : nf.format(Math.round(n)));
export const compact = (n: number) =>
  new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 }).format(n);
