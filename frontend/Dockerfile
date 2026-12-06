FROM node:20-alpine AS build

WORKDIR /app
COPY package*.json ./
RUN npm install

ARG VITE_API_BASE_URL=""
ARG VITE_DEFAULT_CENTER_LAT=23.7925
ARG VITE_DEFAULT_CENTER_LNG=90.4143
ARG VITE_DEFAULT_RADIUS_M=3000

ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_DEFAULT_CENTER_LAT=$VITE_DEFAULT_CENTER_LAT \
    VITE_DEFAULT_CENTER_LNG=$VITE_DEFAULT_CENTER_LNG \
    VITE_DEFAULT_RADIUS_M=$VITE_DEFAULT_RADIUS_M

COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
