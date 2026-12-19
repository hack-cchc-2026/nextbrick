# Lotes en altura: ¿dónde cabe el edificio Baumax de 5 pisos? (19-12-2026)

Trabajo en curso (rama `vicente/cad-lotes-en-altura`). Esta nota se completa a medida que avanza.

## 1. Qué necesita el edificio de 5 pisos

La VIT `baumax-edificio-5p` (ficha Minvu VIT N° 15, ORD. N° 2450 de 29-12-2023; láminas de Baumax):

- huella en cruz de 23,31 × 12,70 m = 274,41 m²;
- 5 pisos, 13,62 m del terreno a la cumbrera;
- 20 departamentos × 2,8 habitantes (OGUC art. 2.1.22) = 56 habitantes;
- 1.372 m² edificados (huella × pisos: la ficha no trae el total; el motor lo estima y lo dice).

Con los 26 lotes de hoy no cabe en ninguno, con ningún régimen (52 evaluaciones). Fallas que suma (un lote puede tener varias): rasante 28, altura 24, distanciamientos 21, dentro del lote 16, densidad 12, constructibilidad 9, ocupación 3, subdivisión 2, uso de suelo 2, antejardín 2.

**Art. 6.2.9: nunca.** El art. 6.2.9 (densificación predial, texto del D.S. 21 de 2025) admite hasta 12 viviendas por predio. El edificio trae 20: el motor lo descarta por `unidades_por_superficie` en cualquier lote, sea del tamaño que sea. Solo puede caber con el régimen general (plan regulador + OGUC).

**Régimen general: lo que pide la zona.**

| parámetro | lo que exige el edificio | cuenta |
|---|---|---|
| altura máxima | ≥ 13,62 m (y ≥ 5 pisos si el plan fija pisos) | cumbrera desde el terreno |
| densidad bruta | superficie bruta ≥ 56 hab ÷ densidad | 200 hab/ha → 2.800 m²; 250 → 2.240 m²; 340 → 1.647 m² |
| constructibilidad | lote ≥ 1.372 m² ÷ CC | CC 2,4 → 572 m²; CC 1,5 → 915 m² |
| ocupación de suelo | lote ≥ 274,41 m² ÷ COS | COS 0,6 → 457 m²; COS 0,4 → 686 m² |
| uso de suelo | vivienda permitida | |

La superficie bruta es el lote más la mitad de la calle del frente (hasta 30 m), así que una calle ancha baja el lote que hace falta.

(Pendiente: tamaño geométrico mínimo por rasante y distanciamientos.)
