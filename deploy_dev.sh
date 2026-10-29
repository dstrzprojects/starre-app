export HOST="dtracker2.tracker.datatask.net"
export BASE_DIR="/home/deploy/source/dtracker2_"
export ENV="dev"

git pull
ssh ${HOST} -p ${PORT:-22} "mkdir -p ${BASE_DIR}${ENV}"
rsync --exclude-from "./rsync_exclude.txt" --delete -r -e "ssh -p ${PORT:-22}" ./ ${HOST}:${BASE_DIR}${ENV}
ssh ${HOST} -p ${PORT:-22} "(cd ${BASE_DIR}${ENV} && rm compose.yaml compose.nginx.yaml .env && cp compose.prod.yaml compose.yaml && cp .env.dev .env)"
ssh ${HOST} -p ${PORT:-22} "(cd ${BASE_DIR}${ENV} && docker compose up --build -d --remove-orphans)"
