import { useEffect, useRef } from 'react';

type Point = { x: number; y: number };
type Bank = { points: Point[]; depth: number; brushedAt: number; seed: number };
type Flake = { x: number; y: number; vx: number; vy: number; size: number; born: number };

/** Snow follows the font contours; brushing spills powder and starts fresh accumulation. */
export function SnowText({ text }: { text: string }) {
  const word = useRef<HTMLSpanElement>(null);
  const layer = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const el = word.current, canvas = layer.current;
    if (!el || !canvas) return;
    let disposed = false, frame = 0, width = 0, height = 0;
    let banks: Bank[] = [], flakes: Flake[] = [];
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    const snow = canvas.getContext('2d');
    if (!snow) return;
    const amount = (bank: Bank, now: number) => bank.brushedAt === 0 ? 1 : Math.min(1, Math.max(0, (now - bank.brushedAt - 800) / 5200));
    const draw = (now: number) => {
      frame = 0;
      if (disposed) return;
      snow.clearRect(0, 0, width, height + 110);
      let growing = false;
      banks.forEach(bank => {
        const fill = amount(bank, now);
        if (fill < 1) growing = true;
        if (fill <= 0) return;
        const points = bank.points;
        snow.beginPath();
        points.forEach((p, i) => {
          const t = i / (points.length - 1);
          const mound = Math.pow(Math.sin(Math.PI * t), .6);
          const lumps = 1 + .22 * Math.sin(t * Math.PI * 5 + bank.seed);
          const y = p.y - bank.depth * fill * mound * lumps;
          if (i === 0) snow.moveTo(p.x, y); else snow.lineTo(p.x, y);
        });
        [...points].reverse().forEach(p => snow.lineTo(p.x, p.y + .6));
        snow.closePath();
        const gradient = snow.createLinearGradient(0, points[0].y - bank.depth, 0, points[0].y + 2);
        gradient.addColorStop(0, '#ffffff');
        gradient.addColorStop(.65, '#f1f9ff');
        gradient.addColorStop(1, '#adcbdc');
        snow.fillStyle = gradient;
        snow.fill();
      });
      flakes = flakes.filter(f => now - f.born < 1050);
      flakes.forEach(f => {
        const age = (now - f.born) / 1000;
        snow.globalAlpha = Math.max(0, 1 - age / 1.05);
        snow.fillStyle = '#f3fbff';
        snow.beginPath();
        snow.arc(f.x + f.vx * age, f.y + f.vy * age + 100 * age * age, f.size, 0, Math.PI * 2);
        snow.fill();
      });
      snow.globalAlpha = 1;
      if (growing || flakes.length) frame = requestAnimationFrame(draw);
    };
    const paint = () => {
      if (disposed) return;
      cancelAnimationFrame(frame);
      const style = getComputedStyle(el);
      width = el.getBoundingClientRect().width;
      height = el.getBoundingClientRect().height;
      if (!width || !height) return;
      const scale = Math.min(devicePixelRatio || 1, 2);
      const mask = document.createElement('canvas');
      mask.width = Math.ceil(width * scale);
      mask.height = Math.ceil(height * scale);
      const ctx = mask.getContext('2d', { willReadFrequently: true });
      canvas.width = mask.width;
      canvas.height = Math.ceil((height + 110) * scale);
      if (!ctx) return;
      ctx.scale(scale, scale);
      snow.setTransform(scale, 0, 0, scale, 0, 0);
      const size = parseFloat(style.fontSize);
      ctx.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
      ctx.letterSpacing = style.letterSpacing === 'normal' ? '0px' : style.letterSpacing;
      const metrics = ctx.measureText(text);
      const ascent = metrics.fontBoundingBoxAscent || metrics.actualBoundingBoxAscent;
      const descent = metrics.fontBoundingBoxDescent || metrics.actualBoundingBoxDescent;
      ctx.fillText(text, 0, (height - ascent - descent) / 2 + ascent);
      const pixels = ctx.getImageData(0, 0, mask.width, mask.height).data;
      const segments: Point[][] = [];
      let segment: Point[] = [];
      for (let x = 0; x < Math.floor(width); x++) {
        let top = -1;
        for (let y = 0; y < mask.height; y++) {
          if (pixels[(y * mask.width + Math.floor(x * scale)) * 4 + 3] > 100) { top = y / scale; break; }
        }
        if (top < 0 || (segment.length && Math.abs(top - segment[segment.length - 1].y) > size * .16)) {
          if (segment.length) segments.push(segment);
          segment = [];
        }
        if (top >= 0) segment.push({ x, y: top });
      }
      if (segment.length) segments.push(segment);
      banks = segments.flatMap((points, index) => {
        if (points.length < size * .09 || index % 5 === 3) return [];
        const bank = points.slice(Math.floor(points.length * .05), Math.ceil(points.length * .94));
        if (bank.length < 3) return [];
        return [{points: bank, depth: Math.min(size * .2, points.length * .5) * (index % 3 === 0 ? 1.1 : .85), brushedAt: 0, seed: index}];
      });
      flakes = [];
      draw(performance.now());
    };
    const brush = (event: PointerEvent) => {
      if (reduced.matches) return;
      const rect = el.getBoundingClientRect();
      const x = event.clientX - rect.left, y = event.clientY - rect.top;
      const now = performance.now();
      let hit = false;
      banks.forEach(bank => {
        const fill = amount(bank, now);
        if (fill < .2 || !bank.points.some(p => Math.abs(p.x - x) < 12 && y > p.y - bank.depth - 12 && y < p.y + 14)) return;
        for (let i = 0; i < 12; i++) {
          const point = bank.points[Math.floor(i * (bank.points.length - 1) / 11)];
          flakes.push({x: point.x, y: point.y - bank.depth * fill * .6, vx: (i - 5.5) * 12, vy: -28 - (i % 4) * 11, size: 1.1 + (i % 3) * .6, born: now});
        }
        bank.brushedAt = now;
        hit = true;
      });
      if (hit && !frame) frame = requestAnimationFrame(draw);
    };
    const observer = new ResizeObserver(paint);
    observer.observe(el);
    void document.fonts.ready.then(paint);
    document.fonts.addEventListener('loadingdone', paint);
    el.addEventListener('pointermove', brush);
    el.addEventListener('pointerdown', brush);
    return () => { disposed = true; cancelAnimationFrame(frame); observer.disconnect(); document.fonts.removeEventListener('loadingdone', paint); el.removeEventListener('pointermove', brush); el.removeEventListener('pointerdown', brush); };
  }, [text]);
  return <span className="snow-word" ref={word}>{text}<canvas className="settled-snow" ref={layer} aria-hidden="true" /></span>;
}
