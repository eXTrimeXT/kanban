# ЛОКАЛКА
docker compose build backend
docker save kanban_backend:latest -o kanban_backend.tar
gzip kanban_backend.tar
scp kanban_backend.tar.gz docker-compose.yml user@server:/opt/kanban/

# СЕРВЕР
cd /opt/kanban
gunzip -f kanban_backend.tar.gz
docker load -i kanban_backend.tar
# создать .env и .env.docker (см. раздел выше)
chmod 600 .env .env.docker
docker compose up -d
docker compose ps