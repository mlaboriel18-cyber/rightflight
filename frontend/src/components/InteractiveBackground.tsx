import { useEffect, useRef, useState } from 'react';

const ORBS = [
  { color: 'rgba(56,189,248,0.22)', size: 480, x: '5%', y: '12%', delay: '0s' },
  { color: 'rgba(52,211,153,0.16)', size: 400, x: '78%', y: '58%', delay: '2s' },
  { color: 'rgba(14,165,233,0.14)', size: 340, x: '52%', y: '6%', delay: '4s' },
];

export function InteractiveBackground() {
  const containerRef = useRef<HTMLDivElement>(null);
  const [mouse, setMouse] = useState({ x: 0.5, y: 0.5 });

  useEffect(() => {
    const onMove = (e: MouseEvent) => {
      setMouse({
        x: e.clientX / window.innerWidth,
        y: e.clientY / window.innerHeight,
      });

      const layers = containerRef.current?.querySelectorAll<HTMLElement>('[data-parallax]');
      if (!layers) return;

      const dx = (e.clientX / window.innerWidth - 0.5) * 2;
      const dy = (e.clientY / window.innerHeight - 0.5) * 2;

      layers.forEach((layer) => {
        const depth = Number(layer.dataset.depth ?? 20);
        layer.style.transform = `translate(${dx * depth}px, ${dy * depth * 0.75}px) scale(1.12)`;
      });
    };

    window.addEventListener('mousemove', onMove);
    return () => window.removeEventListener('mousemove', onMove);
  }, []);

  const blobX = (mouse.x - 0.5) * 60;
  const blobY = (mouse.y - 0.5) * 45;

  return (
    <div ref={containerRef} className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      <div className="absolute inset-0 bg-sky-50" />

      {/* Primary: travelers with luggage — local asset */}
      <div
        data-parallax
        data-depth={24}
        className="absolute inset-[-12%] animate-drift transition-transform duration-500 ease-out"
      >
        <img
          src="/images/bg/luggage-terminal.jpg"
          alt=""
          className="h-full w-full object-cover"
          onError={(e) => {
            e.currentTarget.src = '/images/bg/travelers-1.jpg';
          }}
        />
      </div>

      {/* Secondary layer: travelers walking with bags */}
      <div
        data-parallax
        data-depth={38}
        className="absolute inset-[-10%] animate-drift-reverse transition-transform duration-500 ease-out"
        style={{ opacity: 0.5 }}
      >
        <img
          src="/images/bg/luggage-walk.jpg"
          alt=""
          className="h-full w-full object-cover"
          onError={(e) => {
            e.currentTarget.src = '/images/bg/travelers-2.jpg';
          }}
        />
      </div>

      {/* Mouse-reactive aurora */}
      <div
        className="animate-aurora absolute rounded-full blur-3xl transition-transform duration-300 ease-out"
        style={{
          width: 560,
          height: 560,
          left: `calc(${mouse.x * 100}% - 280px)`,
          top: `calc(${mouse.y * 100}% - 280px)`,
          transform: `translate(${blobX}px, ${blobY}px)`,
          background:
            'radial-gradient(circle, rgba(56,189,248,0.28) 0%, rgba(52,211,153,0.12) 40%, transparent 68%)',
        }}
      />

      {ORBS.map((orb, i) => (
        <div
          key={i}
          className="animate-float-soft absolute rounded-full blur-3xl"
          style={{
            width: orb.size,
            height: orb.size,
            left: orb.x,
            top: orb.y,
            background: `radial-gradient(circle, ${orb.color}, transparent 70%)`,
            animationDelay: orb.delay,
          }}
        />
      ))}

      {/* Light wash — photos remain visible */}
      <div
        className="absolute inset-0"
        style={{
          background:
            'linear-gradient(165deg, rgba(255,255,255,0.58) 0%, rgba(240,249,255,0.52) 40%, rgba(255,255,255,0.62) 100%)',
        }}
      />

      {/* Dot pattern */}
      <svg className="absolute inset-0 h-full w-full opacity-[0.12]" aria-hidden>
        <defs>
          <pattern id="flight-dots" x="0" y="0" width="40" height="40" patternUnits="userSpaceOnUse">
            <circle cx="3" cy="3" r="1.5" fill="#0284c7" />
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill="url(#flight-dots)" />
      </svg>
    </div>
  );
}
