"use client";

import { useState } from "react";

const photos = [
  { src: "/campus/facade.jpg", title: "Façade du campus IIT–ISB", alt: "Les bâtiments de l’IIT et de l’ISB reliés par une passerelle" },
  { src: "/campus/esplanade.webp", title: "Esplanade du campus", alt: "L’esplanade devant les deux bâtiments universitaires" },
  { src: "/campus/espace-travail.jpg", title: "Espace de travail", alt: "Salle de travail équipée de postes informatiques et de tables de groupe" },
  { src: "/campus/travail-en-groupe.jpg", title: "Travail en groupe", alt: "Étudiants travaillant en groupe dans une salle du campus" },
] as const;

function Wave({ edge }: { edge: "top" | "bottom" }) {
  return (
    <svg className={`campus-gallery-wave campus-gallery-wave--${edge}`} viewBox="0 0 1440 64"
      preserveAspectRatio="none" aria-hidden="true" focusable="false">
      <path d="M0 30C120 4 240 4 360 30S600 56 720 30 960 4 1080 30 1320 56 1440 30V64H0Z" />
    </svg>
  );
}

export default function CampusGallery() {
  const [active, setActive] = useState(0);
  const move = (direction: -1 | 1) => setActive((current) => (current + direction + photos.length) % photos.length);

  return (
    <section className="campus-gallery" aria-label="Le campus IIT-ISB en images" aria-roledescription="carrousel"
      onKeyDown={(event) => {
        if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
        if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
          event.preventDefault();
          move(event.key === "ArrowLeft" ? -1 : 1);
        }
      }}>
      <div className="campus-gallery-frame">
        <div className="campus-gallery-images" id="campus-gallery-images">
          {photos.map((photo, index) => (
            <figure key={photo.src} className="campus-gallery-slide" data-active={active === index}
              aria-hidden={active !== index}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={photo.src} alt={photo.alt} loading={index === 0 ? "eager" : "lazy"} decoding="async" />
            </figure>
          ))}
        </div>
        <button className="campus-gallery-button campus-gallery-previous" type="button" onClick={() => move(-1)}
          aria-label="Photo précédente" aria-controls="campus-gallery-images">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m14 6-6 6 6 6" /></svg>
        </button>
        <button className="campus-gallery-button campus-gallery-next" type="button" onClick={() => move(1)}
          aria-label="Photo suivante" aria-controls="campus-gallery-images">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m10 6 6 6-6 6" /></svg>
        </button>
        <div className="campus-gallery-counter" role="status" aria-atomic="true">
          <span className="sr-only">{photos[active].title}. Photo </span>
          {active + 1} / {photos.length}
        </div>
        <Wave edge="top" />
        <Wave edge="bottom" />
      </div>
    </section>
  );
}
