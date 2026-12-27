import { QUE } from "../lib/seguidas";

const DIBUJO = {
  ok: <><circle cx="8" cy="8" r="8" fill="var(--ga)" /><path d="M4.6 8.3l2.3 2.3 4.5-4.8" stroke="var(--pn)" strokeWidth="2" fill="none" /></>,
  demo: <><circle cx="8" cy="8" r="6.9" stroke="var(--ga)" strokeWidth="2" fill="none" /><path d="M6.4 5l4.6 3-4.6 3z" fill="var(--ga)" /></>,
  no: <><circle cx="8" cy="8" r="8" fill="var(--pe)" /><path d="M5.2 5.2l5.6 5.6m0-5.6l-5.6 5.6" stroke="var(--pn)" strokeWidth="2" /></>,
  papel: <><circle cx="8" cy="8" r="6.9" stroke="var(--tx2)" strokeWidth="2" fill="none" /><path d="M8 4.4V8l2.4 1.6" stroke="var(--tx2)" strokeWidth="1.8" fill="none" /></>,
};
export const Icono = ({ k }) => <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">{DIBUJO[k]}</svg>;
export const Sello = ({ g }) => <span className="st"><Icono k={QUE[g][0]} />{QUE[g][2]}</span>;
export const signo = (v) => (v == null ? "s" : v < 0 ? "p" : "g");
