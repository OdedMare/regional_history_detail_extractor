import { MapPin } from "lucide-react";
import { CopyButton } from "@/components/CopyButton";
import { AREA, gridLabel } from "@/lib/labels";
import type { Extraction } from "@/types";

export function PlaceCard({ result }: { result: Extraction }) {
  const { location } = result;
  return (
    <article className="card fact">
      <h3><MapPin size={18} /> איפה</h3>
      <p className="fact-main">
        <span className="fact-big place">
          {location.location_text ?? (result.method === "rules" ? "—" : "לא צוין מקום")}
        </span>
        {!location.location_text && result.method === "rules" && (
          <span className="fact-sub small">שם המקום במילים מחולץ רק במודל</span>
        )}
      </p>
      {location.coordinates.length === 0 ? (
        <p className="muted small">אין נ״צ בדיווח, לכן geo יישאר ריק.</p>
      ) : (
        <ul className="coords">
          {location.coordinates.map((c) => (
            <li key={c.raw}>
              <code dir="ltr">{c.raw}</code>
              <span className="badge">{gridLabel(c.grid)}</span>
              {c.area === "extended" && <span className="badge tone-info">{AREA.extended}</span>}
              <span className="latlon" dir="ltr">{c.lat.toFixed(5)}, {c.lon.toFixed(5)}</span>
              <CopyButton text={`${c.lat}, ${c.lon}`} label="העתק" />
            </li>
          ))}
        </ul>
      )}
      {location.geo_wkt && (
        <div className="wkt">
          <code dir="ltr">{location.geo_wkt}</code>
          <CopyButton text={location.geo_wkt} label="WKT" />
        </div>
      )}
    </article>
  );
}
