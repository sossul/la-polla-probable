# Bot de resultado exacto de Polymarket

Consulta la API publica de Polymarket y muestra el marcador exacto cuyo precio
`Yes` es mayor. No inicia sesion, no necesita claves y no realiza operaciones.

## Uso

Todos los partidos de hoy:

```powershell
python .\polymarket_score_bot.py --today
```

Partidos de una fecha:

```powershell
python .\polymarket_score_bot.py --date 2026-06-14
```

Mostrar las tres opciones mas probables por partido:

```powershell
python .\polymarket_score_bot.py --today --top 3
```

Actualizar los partidos de hoy cada 30 segundos:

```powershell
python .\polymarket_score_bot.py --today --watch 30
```

Un partido concreto:

```powershell
python .\polymarket_score_bot.py "https://polymarket.com/es/sports/world-cup/fifwc-aus-tur-2026-06-14"
```

Mostrar diez resultados:

```powershell
python .\polymarket_score_bot.py "fifwc-aus-tur-2026-06-14" --top 10
```

Actualizar cada 30 segundos:

```powershell
python .\polymarket_score_bot.py "fifwc-aus-tur-2026-06-14" --watch 30
```

Salida para integrar con Telegram, Discord u otro sistema:

```powershell
python .\polymarket_score_bot.py "fifwc-aus-tur-2026-06-14" --json
```

## Interpretacion

El resultado "mas probable" es el de mayor precio de compra `Yes` (`bestAsk`),
igual que el boton visible en Polymarket. No se ordena por volumen. El precio
es una probabilidad implicita de mercado y puede cambiar en tiempo real.

## Pruebas

```powershell
python -m unittest -v
```

## Web

Inicia el servidor:

```powershell
python .\web_server.py
```

Luego abre:

```text
http://127.0.0.1:8000
```

La página muestra todos los partidos de una fecha en la misma vista. Las
flechas cambian de día dentro de una ventana de siete días, comenzando hoy.
Los datos se actualizan automáticamente cada minuto.

## Publicacion

Consulta `PUBLICAR.md` para subir el proyecto a GitHub, desplegarlo en Render y
conectar un dominio propio.
