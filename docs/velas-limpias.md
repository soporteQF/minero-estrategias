# Velas limpias (apagado mientras no exista el archivo privado)

Los contratos públicos 2017 - mar 2024 de NQ tienen bien el máximo y el mínimo de cada minuto, pero el cierre se aparta
más de 1 tick del real en el 20 % de los minutos de 2021, el 28 % de 2022 y el 31 % de 2024 (comprobado contra dos
exportaciones independientes que coinciden entre sí en el 94 a 97 % de los cierres exactos). Además, la serie
pública de NQ de jun a ago 2024 no trae volumen, y ahí el VWAP salía sin ponderar.

`python -m minero.data.limpias NQ --ninjatrader CARPETA --parquet CARPETA` reúne las exportaciones propias en
`MINERO_DATA/raw/privado/{SYM}_limpias.parquet`. `minero.data.build` cambia esas velas sesión por sesión y conserva niveles,
sesiones y cambios de contrato. Sin el archivo, el almacén sale idéntico al de siempre.

- **Nunca subir ese archivo a este repositorio:** es público y los datos de mercado no se pueden redistribuir.
- Los años 2011 a jul-2016 quedan fuera a propósito: son el examen limpio, no datos de búsqueda.
- Con las velas limpias, las 26 estrategias en papel conservan su resultado del examen (25 aprobadas antes y después).

## Cuando el repositorio vuelva a ser privado

1. `python scripts/velas_al_repo.py CARPETA` copia los archivos a `estado/datos/limpias/`. Se niega si el repositorio no es privado.
2. `git add -f estado/datos/limpias`, commit y push.
3. Una corrida completa; se comparan las etapas antes y después.
