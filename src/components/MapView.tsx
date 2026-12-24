"use client";

import { useEffect, useRef } from "react";
import {
  addProtocol,
  AttributionControl,
  type LngLatLike,
  Map as MLMap,
  NavigationControl,
  setWorkerUrl,
  type ExpressionSpecification,
  type GeoJSONSource,
  type MapGeoJSONFeature,
} from "maplibre-gl";
import { Protocol } from "pmtiles";
import "maplibre-gl/dist/maplibre-gl.css";
import { TYPE_COLOR, PROJECT_TYPES, type ProjectType } from "@/lib/projects";

// Copied into /public by scripts/copy-maplibre-worker.mjs (runs before dev and build).
setWorkerUrl("/vendor/maplibre-gl-worker.mjs");
addProtocol("pmtiles", new Protocol().tile);

const BASEMAP = {
  light: "https://tiles.openfreemap.org/styles/positron",
  dark: "https://tiles.openfreemap.org/styles/dark",
};
export type MapTheme = keyof typeof BASEMAP;
export type MapState = "loading" | "ready" | "unavailable";
const OVERVIEW: { center: LngLatLike; zoom: number } = { center: [20, 12], zoom: 1.55 };
const BOUNDARIES_URL = process.env.NEXT_PUBLIC_BOUNDARIES_URL;
const FONT = ["Noto Sans Bold"];

export type PointCollection = GeoJSON.FeatureCollection<GeoJSON.Point>;

export interface FlyTarget {
  center: [number, number];
  zoom: number;
  key: number;
}

interface Props {
  /** Projects with a mapped boundary, as centre points. */
  precise: PointCollection;
  theme: MapTheme;
  onStatus: (state: MapState) => void;
  /** One point per country: "count" is every project without a boundary, "rest" those with no state either. */
  countries: PointCollection;
  /** One point per state or province: how many projects name it. Shown once the map is zoomed in. */
  regions: PointCollection;
  /** Boundary polygons to show, by their id in the tiles, with their type for colour. */
  boundaryTypes: Map<string, ProjectType>;
  selectedId: string | null;
  flyTo: FlyTarget | null;
  onPickProject: (id: string) => void;
  onPickBoundary: (boundaryId: string) => void;
  onPickCountry: (country: string) => void;
  onPickRegion: (country: string, state: string) => void;
}

/** From this zoom on, country totals split into states. */
const REGION_ZOOM = 3.4;

const typeColor: ExpressionSpecification = [
  "match",
  ["get", "type"],
  ...PROJECT_TYPES.flatMap((t) => [t, TYPE_COLOR[t]]),
  TYPE_COLOR.other,
] as unknown as ExpressionSpecification;

function boundaryColor(types: Map<string, ProjectType>): ExpressionSpecification {
  if (!types.size) return TYPE_COLOR.other as unknown as ExpressionSpecification;
  const pairs = [...types].flatMap(([id, t]) => [id, TYPE_COLOR[t]]);
  return ["match", ["get", "project_id"], ...pairs, TYPE_COLOR.other] as unknown as ExpressionSpecification;
}

function boundaryFilter(types: Map<string, ProjectType>): ExpressionSpecification {
  return ["in", ["get", "project_id"], ["literal", [...types.keys()]]];
}

/**
 * Recolour the OpenFreeMap basemap in Flora's palette: turquoise water, soft sage land and
 * greenery, quiet borders and teal labels, so the project markers read first.
 */
const BASEMAP_TINT = {
  light: {
    land: "#f5f8f6", water: "#cbe7e3", waterLine: "#a9d6cf", green: "#e2efe4", ice: "#fbfcfc", built: "#edf2ef",
    border: "#9db9b3", waterLabel: "#3f8a80", countryLabel: "#2f5553", label: "#6b8783", halo: "#f5f8f6",
  },
  dark: {
    land: "#0f1e1e", water: "#0a2d2e", waterLine: "#124042", green: "#132a22", ice: "#172727", built: "#142424",
    border: "#355754", waterLabel: "#5fb3a6", countryLabel: "#a9c7c1", label: "#7f9e99", halo: "#0f1e1e",
  },
};

function tintBasemap(map: MLMap, dark: boolean) {
  const c = BASEMAP_TINT[dark ? "dark" : "light"];
  const set = (id: string, prop: Parameters<MLMap["setPaintProperty"]>[1], value: string | number) => {
    try { map.setPaintProperty(id, prop, value); } catch { /* layer may not take this property */ }
  };
  for (const layer of map.getStyle().layers ?? []) {
    const { id, type } = layer;
    if (type === "background") set(id, "background-color", c.land);
    else if (type === "fill") {
      if (/water/.test(id)) set(id, "fill-color", c.water);
      else if (/park|wood|grass|forest/.test(id)) set(id, "fill-color", c.green);
      else if (/ice|glacier/.test(id)) set(id, "fill-color", c.ice);
      else if (/residential|landuse/.test(id)) set(id, "fill-color", c.built);
    } else if (type === "line") {
      if (/waterway/.test(id)) set(id, "line-color", c.waterLine);
      else if (/boundary/.test(id)) {
        set(id, "line-color", c.border);
        // State and province borders stay faint so country borders and projects stand out.
        if (/state|_3|_4/.test(id)) set(id, "line-opacity", 0.35);
      }
    } else if (type === "symbol") {
      if (/water/.test(id)) set(id, "text-color", c.waterLabel);
      else if (/country/.test(id)) set(id, "text-color", c.countryLabel);
      else if (/label|place|name/.test(id)) set(id, "text-color", c.label);
      set(id, "text-halo-color", c.halo);
    }
  }
}

function addLayers(map: MLMap, p: Props) {
  const dark = p.theme === "dark";
  if (BOUNDARIES_URL) {
    map.addSource("boundaries", {
      type: "vector",
      url: `pmtiles://${BOUNDARIES_URL}`,
      attribution:
        'Boundaries: <a href="https://doi.org/10.5281/zenodo.11459391">Karnik et al. 2024 (Renoster), CC BY 4.0</a>',
    });
    map.addLayer({
      id: "boundary-fill",
      type: "fill",
      source: "boundaries",
      "source-layer": "boundaries",
      minzoom: 3,
      filter: boundaryFilter(p.boundaryTypes),
      paint: { "fill-color": boundaryColor(p.boundaryTypes), "fill-opacity": 0.22 },
    });
    map.addLayer({
      id: "boundary-line",
      type: "line",
      source: "boundaries",
      "source-layer": "boundaries",
      minzoom: 3,
      filter: boundaryFilter(p.boundaryTypes),
      paint: { "line-color": boundaryColor(p.boundaryTypes), "line-width": ["interpolate", ["linear"], ["zoom"], 3, 0.5, 10, 1.8] },
    });
  }

  const countLayers = (id: string, source: string, field: string, label: string, range: { minzoom?: number; maxzoom?: number }, quiet = false) => {
    const filter: ExpressionSpecification = [">", ["get", field], 0];
    map.addLayer({
      id: `${id}-circle`,
      type: "circle",
      source,
      ...range,
      filter,
      paint: {
        "circle-radius": ["interpolate", ["linear"], ["sqrt", ["get", field]], 1, 9, 10, 18, 40, 34],
        "circle-color": quiet ? (dark ? "#0f1e1e" : "#f5f8f6") : dark ? "#123331" : "#d5efea",
        "circle-opacity": quiet ? 0.82 : 0.96,
        "circle-stroke-color": quiet ? (dark ? "#5b7f7a" : "#9db9b3") : dark ? "#4fcbb8" : "#2a988a",
        "circle-stroke-width": 1.5,
      },
    });
    map.addLayer({
      id: `${id}-count`,
      type: "symbol",
      source,
      ...range,
      filter,
      layout: { "text-field": ["get", label], "text-font": FONT, "text-size": 11, "text-allow-overlap": true },
      paint: { "text-color": quiet ? (dark ? "#a9c7c1" : "#4c6b67") : dark ? "#e3f3f0" : "#1d3d3e" },
    });
  };
  map.addSource("countries", { type: "geojson", data: p.countries });
  map.addSource("regions", { type: "geojson", data: p.regions });
  countLayers("country", "countries", "count", "label", { maxzoom: REGION_ZOOM });
  countLayers("country-rest", "countries", "rest", "restLabel", { minzoom: REGION_ZOOM }, true);
  countLayers("region", "regions", "count", "label", { minzoom: REGION_ZOOM });

  map.addSource("precise", {
    type: "geojson",
    data: p.precise,
    cluster: true,
    clusterRadius: 36,
    clusterMaxZoom: 6,
  });
  map.addLayer({
    id: "precise-cluster",
    type: "circle",
    source: "precise",
    filter: ["has", "point_count"],
    paint: {
      "circle-radius": ["interpolate", ["linear"], ["get", "point_count"], 2, 11, 50, 20, 200, 28],
      "circle-color": "#2a988a",
      "circle-opacity": 0.9,
      "circle-stroke-color": dark ? "#b9e3dc" : "#ffffff",
      "circle-stroke-width": 2,
    },
  });
  map.addLayer({
    id: "precise-cluster-count",
    type: "symbol",
    source: "precise",
    filter: ["has", "point_count"],
    layout: {
      "text-field": ["get", "point_count_abbreviated"],
      "text-font": FONT,
      "text-size": 11,
      "text-allow-overlap": true,
    },
    paint: { "text-color": "#ffffff" },
  });
  map.addLayer({
    id: "precise-point",
    type: "circle",
    source: "precise",
    filter: ["!", ["has", "point_count"]],
    paint: {
      "circle-radius": ["interpolate", ["linear"], ["zoom"], 2, 4.5, 10, 7],
      "circle-color": typeColor,
      "circle-stroke-color": dark ? "#b9e3dc" : "#ffffff",
      "circle-stroke-width": 1.5,
    },
  });
  map.addLayer({
    id: "selected-ring",
    type: "circle",
    source: "precise",
    filter: ["==", ["get", "id"], p.selectedId ?? ""],
    paint: {
      "circle-radius": 12,
      "circle-color": "rgba(0,0,0,0)",
      "circle-stroke-color": dark ? "#f2fbf9" : "#1d3d3e",
      "circle-stroke-width": 2,
    },
  });
}

const CLICK_LAYERS = ["precise-point", "precise-cluster", "region-circle", "country-circle", "country-rest-circle", "boundary-fill"];

export default function MapView(props: Props) {
  const el = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MLMap | null>(null);
  const ready = useRef(false);
  const latest = useRef(props);
  const camera = useRef(OVERVIEW);
  const handledTarget = useRef<number | null>(null);
  useEffect(() => {
    latest.current = props;
  });

  useEffect(() => {
    const container = el.current;
    if (!container) return;
    latest.current.onStatus("loading");
    let map: MLMap;
    try {
      map = new MLMap({
        container,
        style: BASEMAP[props.theme],
        ...camera.current,
        minZoom: 1,
        attributionControl: false,
        renderWorldCopies: false,
      });
    } catch {
      container.replaceChildren();
      latest.current.onStatus("unavailable");
      return;
    }
    mapRef.current = map;
    let failed = false;
    const applyTarget = () => {
      const target = latest.current.flyTo;
      if (!target || handledTarget.current === target.key) return;
      handledTarget.current = target.key;
      map.flyTo({ center: target.center, zoom: target.zoom, duration: 950 });
    };
    const fail = () => {
      if (failed) return;
      failed = true;
      ready.current = false;
      latest.current.onStatus("unavailable");
    };
    const timer = window.setTimeout(() => { if (!ready.current) fail(); }, 18000);
    map.getCanvas().addEventListener("webglcontextlost", fail);

    map.addControl(new NavigationControl({ showCompass: false }), "top-right");
    map.addControl(
      new AttributionControl({
        compact: true,
        customAttribution:
          'Projects: <a href="https://gspp.berkeley.edu/berkeley-carbon-trading-project/offsets-database">Berkeley Carbon Trading Project, CC BY 4.0</a> · Places: <a href="https://www.naturalearthdata.com/">Natural Earth</a>, <a href="https://www.geonames.org/">GeoNames</a>',
      }),
      "bottom-right",
    );

    map.on("load", () => {
      // Start with the credits folded behind the (i) button so they don't sit on top of the legend.
      map.getContainer().querySelector(".maplibregl-ctrl-attrib")?.classList.remove("maplibregl-compact-show");
      if (failed) return;
      window.clearTimeout(timer);
      try {
        tintBasemap(map, latest.current.theme === "dark");
        addLayers(map, latest.current);
        ready.current = true;
        latest.current.onStatus("ready");
        applyTarget();
      } catch {
        fail();
      }
    });

    const pad = () => (window.matchMedia("(pointer: coarse)").matches ? 12 : 4);
    const hit = (pt: { x: number; y: number }): MapGeoJSONFeature[] => {
      const layers = CLICK_LAYERS.filter((id) => map.getLayer(id));
      if (!layers.length) return [];
      const d = pad();
      return map.queryRenderedFeatures(
        [
          [pt.x - d, pt.y - d],
          [pt.x + d, pt.y + d],
        ],
        { layers },
      );
    };

    map.on("click", async (e) => {
      const hits = hit(e.point);
      const byLayer = (id: string) => hits.find((f) => f.layer.id === id);
      const point = byLayer("precise-point");
      if (point) return latest.current.onPickProject(String(point.properties.id));
      const cluster = byLayer("precise-cluster");
      if (cluster) {
        const src = map.getSource<GeoJSONSource>("precise");
        const zoom = await src?.getClusterExpansionZoom(cluster.properties.cluster_id as number).catch(() => undefined);
        if (mapRef.current !== map || failed) return;
        const [lng, lat] = (cluster.geometry as GeoJSON.Point).coordinates;
        return map.easeTo({ center: [lng, lat], zoom: zoom ?? map.getZoom() + 2 });
      }
      const region = byLayer("region-circle");
      if (region) return latest.current.onPickRegion(String(region.properties.country), String(region.properties.state));
      const boundary = byLayer("boundary-fill");
      if (boundary) return latest.current.onPickBoundary(String(boundary.properties.project_id));
      const country = byLayer("country-circle") ?? byLayer("country-rest-circle");
      if (country) return latest.current.onPickCountry(String(country.properties.country));
    });
    map.on("mousemove", (e) => {
      map.getCanvas().style.cursor = hit(e.point).length ? "pointer" : "";
    });

    return () => {
      window.clearTimeout(timer);
      camera.current = { center: map.getCenter(), zoom: map.getZoom() };
      map.getCanvas().removeEventListener("webglcontextlost", fail);
      ready.current = false;
      map.remove();
      mapRef.current = null;
    };
  }, [props.theme]);

  // Keep the map's data in step with the filters.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const apply = () => {
      map.getSource<GeoJSONSource>("precise")?.setData(props.precise);
      map.getSource<GeoJSONSource>("countries")?.setData(props.countries);
      map.getSource<GeoJSONSource>("regions")?.setData(props.regions);
      if (map.getLayer("boundary-fill")) {
        const filter = boundaryFilter(props.boundaryTypes);
        map.setFilter("boundary-fill", filter);
        map.setFilter("boundary-line", filter);
        const color = boundaryColor(props.boundaryTypes);
        map.setPaintProperty("boundary-fill", "fill-color", color);
        map.setPaintProperty("boundary-line", "line-color", color);
      }
    };
    if (ready.current) apply();
  }, [props.precise, props.countries, props.regions, props.boundaryTypes]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready.current) return;
    map.setFilter("selected-ring", ["==", ["get", "id"], props.selectedId ?? ""]);
  }, [props.selectedId]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready.current || !props.flyTo || handledTarget.current === props.flyTo.key) return;
    handledTarget.current = props.flyTo.key;
    map.flyTo({ center: props.flyTo.center, zoom: props.flyTo.zoom, duration: 950 });
  }, [props.flyTo]);

  // MapLibre styles its container position: relative, so the sizing lives on a wrapper.
  return (
    <div className="absolute inset-0">
      <div ref={el} className="h-full w-full" />
    </div>
  );
}
