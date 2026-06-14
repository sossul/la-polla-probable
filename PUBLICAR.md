# Publicar La Polla Probable

## Recomendacion

- Codigo: GitHub
- Hosting: Render Web Service
- Dominio: Cloudflare Registrar

## 1. Subir el codigo a GitHub

1. Crea un repositorio nuevo y vacio en GitHub.
2. Abre PowerShell dentro de esta carpeta.
3. Ejecuta:

```powershell
git init
git add .
git commit -m "Primera version publica"
git branch -M main
git remote add origin URL_DE_TU_REPOSITORIO
git push -u origin main
```

## 2. Publicar en Render

1. Entra a https://dashboard.render.com/.
2. Selecciona `New` y luego `Blueprint`.
3. Conecta GitHub y elige el repositorio.
4. Render detectara `render.yaml`.
5. Confirma la creacion del servicio.

Al terminar obtendras una direccion parecida a:

```text
https://la-polla-probable.onrender.com
```

Cada nuevo `git push` desplegara los cambios automaticamente.

## 3. Comprar el dominio

1. Entra a https://dash.cloudflare.com/.
2. Abre `Domain Registration` y luego `Register Domains`.
3. Busca el nombre disponible.
4. Revisa especialmente el valor de renovacion anual.
5. Compra y verifica el correo del titular.

Ideas de nombre:

- pollaprobable.com
- marcadorprobable.com
- resultadoprobable.com
- lapollamundial.com

## 4. Conectar el dominio

1. En Render abre el servicio.
2. Ve a `Settings` y `Custom Domains`.
3. Agrega el dominio comprado.
4. Render mostrara los registros DNS que debes crear.
5. Copialos en `Cloudflare > DNS > Records`.
6. Vuelve a Render y pulsa `Verify`.

Render genera y renueva el certificado HTTPS automaticamente.

## Costos

- Dominio: depende de la extension y se paga por ano.
- Render Free: sirve para pruebas, pero se apaga despues de 15 minutos sin
  visitas y puede demorar alrededor de un minuto en despertar.
- Para una publicacion con usuarios, cambia el servicio de Render a una
  instancia pagada para evitar esa espera.
