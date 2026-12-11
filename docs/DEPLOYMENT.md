# SignReady web — Deploy

Corre en la **misma VM que Balance360 y FactuMov** (`192.168.100.16`), detrás de **srv-nginx**
(`192.168.100.9`), que termina el HTTPS. Son dos contenedores y solo `web` publica puerto:

| Servicio | Qué es | Puerto |
|---|---|---|
| `app` | FastAPI + pikepdf + pdfplumber | ninguno publicado |
| `web` | nginx: sirve la SPA y proxea `/api` al `app` | **8002** |

```
navegador → srv-nginx .9 :443 → VM .16 :8002 → web (nginx) → app :8000
```

No hay base de datos ni `.env`. Los .zip se guardan en el volumen `jobs` y se borran solos a
la hora.

## Primer arranque (en la `.16`)

```bash
cd ~
git clone https://github.com/JohnnySalvati/SignReady.git signready
cd signready
docker compose -f docker-compose.prod.yml up -d --build
curl -s http://127.0.0.1:8002/api/health/     # {"status":"ok"}
```

## srv-nginx (en la `.9`)

Un server block como el de FactuMov, con el nombre que se elija (por ejemplo
`signready.insoft.net.ar`, que tiene que apuntar a srv-nginx en el DNS):

```nginx
server {
    listen 443 ssl;
    server_name signready.insoft.net.ar;
    # ssl_certificate / ssl_certificate_key: igual que los otros sitios

    client_max_body_size 500m;     # un lote entero va en un solo POST
    proxy_read_timeout 600s;
    proxy_send_timeout 600s;

    location / {
        proxy_pass http://192.168.100.16:8002;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

La app **no tiene login**. Si el sitio queda accesible desde internet, conviene limitarlo en
este server block (`allow` con la IP de la oficina + `deny all`, o `auth_basic`).

## Actualizar

```bash
cd ~/signready && git pull && docker compose -f docker-compose.prod.yml up -d --build
```

## Desarrollo local

```bash
cd backend && uv sync && uv run fastapi dev src/signready/main.py   # :8000
cd frontend && npm install && npm run dev                          # :5174, proxea /api
cd backend && uv run pytest                                        # usa los PDFs del repo
```
