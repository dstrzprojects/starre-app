FROM node:24-alpine as build

WORKDIR /app

ENV PATH=${PATH}:./node_modules/.bin
ENV NODE_PATH=/usr/src/app/node_modules

COPY package*.json ./

# run npm install
RUN npm ci

COPY . ./
RUN npm run build

# nginx base image
FROM nginx:1.16.0-alpine

# copy static contents of project to nginx html
COPY --from=build /app/dist/frontend/browser /usr/share/nginx/html
COPY --from=build /app/nginx.default.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
CMD ["/bin/sh",  "-c", "exec nginx -g 'daemon off;'"]
