FROM node:20-alpine AS build
WORKDIR /app
# Pass --build-arg VITE_API_URL=... to target a non-local API without a local .env file.
ARG VITE_API_URL=http://localhost:4100
ENV VITE_API_URL=${VITE_API_URL}
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 3100
