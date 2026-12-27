/* La Q de QuantMiner: su cola es el pico del minero. El hueco es una máscara para que sirva sobre cualquier fondo */
const PICO = "M30.6 12.2C31.6 22 22.4 31.4 11.6 30.4C19.4 26.6 26.6 19.8 30.6 12.2Z";
export default function Marca({ arriba }) {
  const id = arriba ? "m-arriba" : "m-lado";
  return (
    <a href="#hoy" className={arriba ? "marca arriba" : "marca"} aria-label="QuantMiner, ir a Hoy">
      <svg viewBox="0 0 32 32" width={arriba ? 24 : 30} height={arriba ? 24 : 30} aria-hidden="true">
        <mask id={id}><path d="M0 0H32V32H0z" fill="#fff" /><path d={PICO} fill="#000" stroke="#000" strokeWidth="4" strokeLinejoin="round" /><path d="M14.5 14.5L24 24" stroke="#000" strokeWidth="8.4" /></mask>
        <circle cx="14" cy="14" r="10" fill="none" stroke="var(--tx)" strokeWidth="4.6" mask={`url(#${id})`} />
        <path d="M15.4 15.4L23 23" stroke="var(--v)" strokeWidth="4.2" strokeLinecap="round" /><path d={PICO} fill="var(--v)" />
      </svg>QuantMiner
    </a>
  );
}
