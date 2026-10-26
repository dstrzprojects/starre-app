FROM nginx:1.19

RUN rm /etc/nginx/conf.d/default.conf
COPY nginx.conf /etc/nginx/conf.d
HEALTHCHECK --interval=1m --timeout=1m --retries=1 CMD \
    test `curl --retry 2 --max-time 300 --connect-timeout 300 --retry-delay 1 -s -o /dev/null -w "%{http_code}" http://localhost/api/health/` = 200 && \
    test `curl --retry 2 --max-time 300 --connect-timeout 300 --retry-delay 1 -s -o /dev/null -w "%{http_code}" http://localhost/` = 200 || \
    kill 1
