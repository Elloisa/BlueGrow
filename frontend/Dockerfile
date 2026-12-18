# Imagen del frontend: compila con Node y sirve los archivos estáticos con nginx.
# VITE_API_URL se incrusta en el build (no en tiempo de ejecución): es la URL del backend
# tal como la ve el navegador del usuario.

FROM node:20-alpine AS build
WORKDIR /app
COPY package.json ./
RUN npm install
COPY . .
ARG VITE_API_URL=http://localhost:8000
RUN npm run build

FROM nginx:1.27-alpine
ENV PORT=8080
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]
