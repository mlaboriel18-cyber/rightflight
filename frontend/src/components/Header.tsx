import { AIRLINE_LOGOS } from '../constants/airlines';

export function Header() {
  return (
    <header className="header-shell relative isolate overflow-hidden rounded-3xl border border-white/80 shadow-[0_20px_60px_rgba(15,23,42,0.1)]">
      {/* 18 logos × 1 each — 6×3 mobile, 9×2 desktop, zero gaps */}
      <div className="header-mosaic absolute inset-0 grid h-full w-full" aria-hidden>
        {AIRLINE_LOGOS.map((airline) => (
          <div
            key={airline.name}
            className="header-mosaic-cell flex min-h-0 min-w-0 items-center justify-center bg-white"
          >
            <img
              src={airline.src}
              alt=""
              className="header-mosaic-logo"
              loading="eager"
              draggable={false}
            />
          </div>
        ))}
      </div>

      <div className="header-content relative z-10 flex flex-col items-center justify-center px-6 py-10 text-center sm:py-12">
        <div className="header-title-wrap">
          <p className="header-tagline mb-3 text-[11px] font-bold uppercase tracking-[0.35em] text-sky-900">
            Convenience-ranked travel
          </p>
          <h1 className="header-title text-7xl sm:text-8xl lg:text-9xl">
            Right<span className="text-sky-600">Flight</span>
          </h1>
        </div>
      </div>
    </header>
  );
}
