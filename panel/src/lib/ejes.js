import { num, usd } from "./fmt";

export const esc = (d0, d1, r0, r1) => (v) => r0 + ((v - d0) / (d1 - d0 || 1)) * (r1 - r0);
export function cortes(a, b, n) {
  const p = 10 ** Math.floor(Math.log10((b - a) / n || 1)), r = (b - a) / n / p;
  const s = p * (r >= 7 ? 10 : r >= 3.5 ? 5 : r >= 1.5 ? 2 : 1), o = [];
  for (let v = Math.ceil(a / s) * s; v <= b + s * 1e-6; v += s) o.push(Math.abs(v) < s * 1e-6 ? 0 : v);
  return o;
}
export const cortoUsd = (v) => (Math.abs(v) >= 1000 ? `${v < 0 ? "−" : ""}$${num(Math.abs(v) / 1000, Math.abs(v) % 1000 ? 1 : 0)} k` : usd(v));
