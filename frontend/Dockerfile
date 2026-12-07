# Image du frontend : build de production Next.js.
FROM node:24-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

# Les variables NEXT_PUBLIC_* sont figées dans le JavaScript au moment du build :
# l'adresse est celle que le NAVIGATEUR utilise pour joindre l'API.
ARG NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
ARG NEXT_PUBLIC_CHAT_TIMEOUT_MS=130000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL \
    NEXT_PUBLIC_CHAT_TIMEOUT_MS=$NEXT_PUBLIC_CHAT_TIMEOUT_MS \
    NEXT_TELEMETRY_DISABLED=1

COPY . .
RUN npm run build

FROM node:24-alpine
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1

COPY --from=build /app/package.json /app/package-lock.json ./
RUN npm ci --omit=dev
COPY --from=build /app/.next ./.next
COPY --from=build /app/public ./public

EXPOSE 3000
CMD ["npm", "start"]
