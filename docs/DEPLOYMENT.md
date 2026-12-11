# SignReady web — Deploy

Corre en la **misma VM que Balance360 y FactuMov** (`192.168.100.16`), detrás de **srv-nginx**
(`192.168.100.9`), que termina el HTTPS. Son dos contenedores y solo `web` publica puerto:

| Servicio | Qué es | Puerto |
|---|---|---|
| `app` | FastAPI + pikepdf + pdfplumber | ninguno publicado |
| `web` | nginx: sirve la SPA y proxea `/api` al `app` | **8020** |

```
navegador → srv-nginx .9 :443 → VM .16 :8020 → web (nginx) → app :8000
```

No hay base de datos ni `.env`. Los .zip se guardan en el volumen `jobs` y se borran solos a
la hora.

## Primer arranque (en la `.16`)

El 8002 lo usa otra app FastAPI de la VM, por eso SignReady va en el **8020**. Antes de
levantar, ✅ **SEGURO** (solo consulta) para confirmar que está libre (no tiene que mostrar nada):

```bash
sudo ss -ltnp | grep ':8020 '
docker ps --format '{{.Names}}\t{{.Ports}}' | grep 8020
```

```bash
cd ~
git clone https://github.com/JohnnySalvati/SignReady.git signready
cd signready
docker compose -f docker-compose.prod.yml up -d --build
curl -s http://127.0.0.1:8020/api/health/     # {"status":"ok"} (el resto del sitio da 403 desde acá)
```

## Acceso: solo web y solo desde AOMA

La app **no tiene login**, así que se limita por IP: solo entra la IP pública fija de AOMA,
**`190.111.232.77`**. Las PCs de AOMA tienen IP dinámica dentro de su red, pero todas salen a
internet por esa misma IP, que es la que ve srv-nginx. Cualquier otro origen recibe un 403.

Son tres capas, cada una por si falla la anterior:

1. **srv-nginx** (`.9`) solo deja pasar `190.111.232.77`.
2. **El nginx del contenedor** (`frontend/nginx.conf`) repite la misma regla, y solo le cree
   el `X-Forwarded-For` a la `.9`: si alguien llega directo al 8020, se evalúa su propia IP
   y no la que diga el header.
3. **Firewall en la VM** (`.16`): el 8020 solo acepta conexiones desde la `.9`.

Desde la red interna el cliente no llega con la IP pública sino con la privada, así que
también se permiten `192.168.100.0/24` (la LAN de los servidores, donde están las PCs de AOMA)
y `192.168.5.0/24` (la red de InSoft). Para sumar otra red hay que agregarla en las capas 1 y 2.

Si AOMA cambia de IP pública, hay que actualizarla en el server block de srv-nginx y en
`frontend/nginx.conf` (y redeployar).

### 1. srv-nginx (en la `.9`)

Va en `192.168.100.9`, con la convención de ese server: un archivo por dominio en
`/etc/nginx/sites-available/` con su symlink en `sites-enabled/`. El dominio
(`signready.insoft.net.ar`) tiene que apuntar a srv-nginx en el DNS **antes** del `certbot`.

Igual que FactuMov, se escribe con `listen 80` y `certbot` agrega después el 443, el
certificado y el redirect. **El allow/deny va dentro de `location /` y no en el `server`**:
Let's Encrypt valida (y renueva cada 60 días) pidiendo `/.well-known/acme-challenge/` desde sus
propios servidores, y un `deny all` a nivel `server` le contestaría 403.

`/etc/nginx/sites-available/signready.insoft.net.ar`:

```nginx
server {
    listen 80;
    server_name signready.insoft.net.ar;

    # Let's Encrypt tiene que poder validar desde cualquier IP.
    location /.well-known/acme-challenge/ {
        allow all;
        root /var/www/html;
    }

    location / {
        # Solo AOMA (IP pública fija). La app no tiene login.
        # Solo AOMA y la red interna. La app no tiene login.
        allow 190.111.232.77;   # AOMA desde internet
        allow 192.168.100.0/24; # LAN de los servidores y AOMA
        allow 192.168.5.0/24;   # red de InSoft
        deny all;

        proxy_pass http://192.168.100.16:8020;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 500m;     # un lote entero va en un solo POST
        proxy_read_timeout 600s;
        proxy_send_timeout 600s;
    }
}
```

🟡 **CAMBIA CONFIGURACIÓN en srv-nginx (`.9`)**, no borra nada:

```bash
sudo ln -s /etc/nginx/sites-available/signready.insoft.net.ar /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d signready.insoft.net.ar
sudo nginx -t && sudo systemctl reload nginx
```

### 3. Firewall del 8020 (en la `.16`)

Docker publica sus puertos saltándose `ufw`, así que la regla va en la cadena `DOCKER-USER`,
que Docker respeta y no pisa. Se compara contra el puerto original (8020) porque esa cadena
ve el paquete ya traducido al 80 del contenedor.

🟡 **CAMBIA CONFIGURACIÓN en la VM `.16`** (firewall), no borra datos:

```bash
sudo iptables -I DOCKER-USER -p tcp -m conntrack --ctorigdstport 8020 --ctdir ORIGINAL \
     ! -s 192.168.100.9 -j DROP
sudo apt-get install -y iptables-persistent    # para que sobreviva al reinicio
sudo netfilter-persistent save
```

✅ **SEGURO** (solo consulta), para verificar:

```bash
sudo iptables -L DOCKER-USER -n --line-numbers
curl -s -o /dev/null -w "%{http_code}\n" http://192.168.100.16:8020/   # desde otra PC de la LAN: no conecta
```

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
