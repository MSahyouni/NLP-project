FROM node:20-alpine AS deps

WORKDIR /app/apps/web

COPY apps/web/package*.json ./
RUN npm ci

FROM node:20-alpine AS builder

WORKDIR /app/apps/web

COPY --from=deps /app/apps/web/node_modules ./node_modules
COPY apps/web ./
RUN npm run build

FROM node:20-alpine AS runner

WORKDIR /app/apps/web
ENV NODE_ENV=production

COPY apps/web/package*.json ./
RUN npm ci --omit=dev

COPY --from=builder /app/apps/web/.next ./.next
COPY --from=builder /app/apps/web/public ./public
COPY --from=builder /app/apps/web/next.config.js ./next.config.js

EXPOSE 3000

CMD ["npm", "start", "--", "-p", "3000"]