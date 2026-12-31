FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# Release tag (v1.2.0) passed by the CI, shown in the user menu.
ARG APP_VERSION=dev
RUN echo "export const APP_VERSION = '${APP_VERSION}';" > src/environments/version.ts
RUN npm run build -- --configuration production

# The help, a static site of its own.
FROM node:22-alpine AS help
WORKDIR /help
COPY help/package.json help/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY help/ ./
RUN npm run build

FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist/quel-talent/browser /usr/share/nginx/html
COPY --from=help /help/.vitepress/dist /usr/share/nginx/html/help
EXPOSE 80
