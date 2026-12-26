# Velas limpias, con candado

Los contratos públicos 2017 - mar 2024 de NQ tienen bien el máximo y el mínimo de cada minuto, pero el cierre se aparta
más de 1 tick del real en el 20 % de los minutos de 2021, el 28 % de 2022 y el 31 % de 2024 (comprobado contra dos
exportaciones independientes que coinciden entre sí en el 94 a 97 % de los cierres exactos). Además, la serie
pública de NQ de jun a ago 2024 no trae volumen, y ahí el VWAP salía sin ponderar.

`python -m minero.data.limpias NQ --ninjatrader CARPETA --parquet CARPETA` reúne las exportaciones propias en
`MINERO_PRIVADO/busqueda/{SYM}_limpias.parquet`. `minero.data.build` cambia esas velas sesión por sesión y conserva niveles,
sesiones y cambios de contrato.

## El candado

- Las velas están en `estado/velas/`, cifradas con libsodium (SealedBox). Se cierran con la llave pública
  (`estado/velas/llave.json`) y solo se abren con la contraseña guardada en GitHub como secreto `VELAS_CLAVE`.
- Cada corrida las abre en una carpeta temporal fuera del repositorio y de las cachés. Antes de guardar, `revisar` corta la
  corrida si hay velas abiertas entre los archivos. Los PR de forks no reciben la clave.
- Sin la clave, o con otra, la corrida sigue solo con las fuentes públicas y lo avisa en sus errores.
- `examen/` (2014 a jul-2016) solo lo lee el examen, una vez por estrategia. `reserva/` (2011 a 2013) no se abre: el programa se niega.
- La contraseña tiene que ser al azar y larga: los archivos cerrados quedan a la vista de cualquiera.

## Agregar velas nuevas

`python -m minero.data.candado_velas cerrar CARPETA`, `git add -f estado/velas`, commit y push. No hace falta la contraseña.

## Quitar el candado (repositorio privado)

Flujo **Velas** en Actions, acción `quitar`. Se niega si el repositorio no es privado. Antes de volverlo público hay que
sacar `estado/velas/abiertas/`, y aun así el historial las conserva.
