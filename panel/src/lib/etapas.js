// Un solo sitio para los grupos, los sellos y sus textos
export const GRUPOS = [
  { k: "escalar", t: "Para subir el tamaño", corto: "Subir tamaño", d: "Mostraron en papel lo mismo que en su historial. Se puede subir poco a poco.", sello: "Lista para subir el tamaño" },
  { k: "micro", t: "Con 1 micro", corto: "1 micro", d: "También sirven para una evaluación barata, sin subir el tamaño.", sello: "Lista para 1 micro" },
  { k: "demo", t: "Para tu demo", corto: "Tu demo", d: "En tu cuenta demo, con 1 micro. Todavía no con dinero real.", sello: "Lista para tu demo" },
  { k: "cerca", t: "Cerca de servir", corto: "Cerca", d: "Si siguen igual, en unos dos meses o menos podrían ir con 1 micro. Todavía no las operes.", sello: "Cerca de servir, sigue en papel" },
  { k: "alerta", t: "En alerta", corto: "Alerta", d: "Van peor de lo esperado. No las operes.", sello: "En alerta" },
  { k: "papel", t: "En pruebas", corto: "En pruebas", d: "El minero las sigue en papel y les falta más de dos meses. No las operes con dinero real.", sello: "Sigue en papel" },
  { k: "retirada", t: "Retiradas", corto: "Retiradas", d: "Dejaron de comportarse como en su historial. No las operes.", sello: "Retirada" },
  { k: "guardada", t: "Guardadas", corto: "Guardadas", d: "Aprobaron el examen, sin papel ni demo. Son para mirarlas en el gráfico, no para operarlas.", sello: "Guardada, solo aprobó el examen" },
];
// lo que sirve o está por servir. Una en alerta solo sale aquí si ya la podrías estar operando
export const aLaVista = (x) => ["escalar", "micro", "demo", "cerca"].includes(x.g) || (x.g === "alerta" && ((x.e || 0) >= 3 || x.d?.[2] > 0));
export const grupoDe = (k) => GRUPOS.find((g) => g.k === k);

export const SELLOS = [
  { k: "ex", t: "Examen", d: "Pasó las pruebas de resistencia: costos dobles, otros mercados, otras velas, números movidos.", falta: "No pasó el examen." },
  { k: "an", t: "Años guardados", d: "Funcionó de 2014 a 2016, años que el minero nunca usó para crearla.", falta: "Falta probarla en los años que nadie usó.", duda: "En los años guardados quedó en duda: no alcanzan para confirmarla ni para descartarla.", no: "En los años guardados no se sostuvo.", sin: "No hay años guardados para este mercado." },
  { k: "pa", t: "Papel", d: "Al menos 30 operaciones simuladas en vivo que se parecen a su historial.", falta: "Faltan 30 operaciones en papel que se parezcan a su historial." },
  { k: "de", t: "Tu demo", d: "Tus operaciones en demo cuadran con las del minero.", falta: "Falta tu demo: 10 sesiones y 5 operaciones que cuadren con el minero." },
];

export const MERCADO = { NQ: "Nasdaq", ES: "S&P 500", YM: "Dow", ETH: "Ether", BTC: "Bitcoin", USDJPY: "Dólar yen", EURUSD: "Euro dólar", GBPUSD: "Libra dólar" };
