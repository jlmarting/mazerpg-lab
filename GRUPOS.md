# Mapeo de grupos GLB → rig

El GLB nombra cada pieza (`g/torso`, `g/cuello`, `g/thigh_l`, `g/casco_cresta`…). El rig necesita saber a qué articulación cuelga cada una.

Desde **F3a** la regla canónica vive en `runtime/src/personajes-runtime.ts` (`grupoDeNodo()`), y el juego la consume desde la copia vendorizada `src/render/runtime/`. El banco (`destino()` en `anim.tpl.html`) sigue teniendo su copia de autoría hasta F3b; si se toca una regla, hay que mantener las dos hasta que el banco migre al runtime. Este documento es la referencia para no perder piezas.

## Grupos canónicos actuales

| Grupo | Qué cubre |
|---|---|
| `pelvis` | pieza que une las dos caderas |
| `torso`, `petoT` | torso, peto, faldar, túnica, gambesón, cinturón, rótulas de cintura/cuello/hombro |
| `cuello`, `casco`, `pelo` | cabeza, cuello, casco, capucha, capirote, pelo |
| `homT`, `homAL`, `homAR` | hombreras, rerebrazales |
| `guantL/R`, `bracL/R` | guanteletes, brazales, codales |
| `faldL/R` | quijotes, faldones, escarcelas |
| `grebL/R`, `botL/R` | grebas, rodilleras, botas |
| `cadL/R`, `rodL/R`, `tobL/R` | muslo, espinilla, pie |
| `homL/R`, `codL/R`, `munL/R` | brazo, antebrazo, mano |
| `armaR`, `escL`, `vaina` | arma, escudo, vaina |
| `espalda`, `mochila` | espaldar, mochila, carcaj |

## Reglas por nombre

Las reglas canónicas viven desde F3a en `runtime/src/personajes-runtime.ts` (`grupoDeNodo()`), consumidas por el juego desde su copia vendorizada. El banco conserva `destino()` en `anim.tpl.html` como runtime de autoría hasta F3b; son casi idénticas. Resumen:

- **Lado**: el token `l`/`r` del nombre (`bota_l_suela`, `hombrera_r_lame1`, `brazal_l`).
- **Armadura**: `hombrera_` → `homT`; `rerebrazal_` → `homAL/R`; `guantelete_` → `guantL/R`; `brazal_`/`codal_` → `bracL/R`; `quijote_`/`faldon_`/`escarcela_` → `faldL/R`; `greba_`/`rodillera_` → `grebL/R`; `bota_` → `botL/R`; `casco_` → `casco`.
- **Tela/cuero**: `capirote`/`capucha` → `casco`; `tunica`/`gambeson`/`cinturon` → `torso`; `baston`/`arco`/`falchion` → `armaR`; `carcaj` → `mochila`; `espalda` → `espalda`; `escudo` → `escL`; `vaina` → `vaina`.
- **Cuerpo**: `torso`/`costilla_`/`columna`/`cola`/`borla`/`ala_` → `torso`; `cuello`/`craneo`/`oreja_`/`ojo_`/`iris_`/`pupila_`/`labio_`/`brillo_`/`ceja_`/`nariz`/`boca`/`hocico`/`colmillo_`/`cuerno_` → `cuello`; `thigh_l/r` → `cadL/R`; `shin_l/r` → `rodL/R`; `foot_l/r`/`pezuna_l/r` → `tobL/R`; `uparm_l/r` → `homL/R`; `forearm_l/r` → `codL/R`; `hand_l/r`/`pulgar_l/r` → `munL/R`.
- **Rótulas**: van con el hueso **padre** (la esfera tapa la cuña del hijo): `rotula_cuello/cintura/cadera_/hombro_` → `torso`; `rotula_rodilla_` → `cadL/R`; `rotula_tobillo_` → `rodL/R`; `rotula_codo_` → `homL/R`; `rotula_muneca_` → `codL/R`.
- **Pelo**: solo la variante pedida (`pelo_<variante>__...`); el resto se descarta. El pelo va a su grupo para que el casco lo oculte.

## Invariante

Una pieza **sin grupo** o **sin pivote** no se dibuja y no avisa. Cualquier regla nueva debe cubrir:

1. `grupoDeNodo()` en `runtime/src/personajes-runtime.ts` (fuente canónica);
2. `destino()` en `anim.tpl.html` (banco de autoría, hasta F3b);
3. un caso en `pivoteDe()` si el grupo es nuevo.

El test de contrato de F1 cubre articulaciones e items; `runtime/test/runtime.test.mjs` cubre el mapeo, pivotes y un golden de matrices. Si una pieza nueva no aparece en el banco, la causa está aquí.
