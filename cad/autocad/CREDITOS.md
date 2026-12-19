# Créditos

El puente con AutoCAD (`cad/autocad/`) es código propio de NextBrick. Toma tres ideas de otro
proyecto, sin copiar archivos:

**autocad-mac-mcp**, de okanbskn: <https://github.com/okanbskn/autocad-mac-mcp>
(revisado en el commit `cd9dc78`, del 16-12-2026)

- **Intercambio por archivos en una carpeta.** Funciona en AutoCAD para Mac, que no tiene
  ActiveX/COM ni diccionario de AppleScript: AutoLISP escribe un pedido y lee la respuesta.
  Nuestra versión es distinta en tres cosas:
  - los pedidos van en JSON;
  - la respuesta no se ejecuta con `load` ni con `eval` libre: se lee forma por forma y solo se
    aceptan las funciones `nb:` de una lista blanca, con argumentos que son datos;
  - un «latido» avisa si el puente está corriendo.
- **Escribir primero a un archivo temporal y después renombrarlo**, para que el otro lado nunca
  lea un archivo a medio escribir.
- **El modo «teclas» de `mcp_autocad.py`:** activar AutoCAD, pulsar Esc dos veces y escribir el
  comando más Enter con System Events, y el aviso cuando macOS niega el permiso de Accesibilidad.
  El AppleScript de `mcp_autocad.py` está escrito de nuevo. El comando escrito siempre es `NBRUN`
  y llega como argumento, sin armar texto con él.

No se tomó nada de geongyeelee/autocad-mcp; tampoco se siguió su enfoque de plugin nativo con TCP.

Licencia de autocad-mac-mcp:

```
MIT License

Copyright (c) 2026 okanbskn

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
