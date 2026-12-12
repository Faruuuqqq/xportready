FROM node:22-trixie-slim AS build
WORKDIR /web
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
ARG API_UPSTREAM=http://web:8000
ENV API_UPSTREAM=$API_UPSTREAM NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM gcr.io/distroless/nodejs22-debian13:nonroot AS runtime
WORKDIR /web
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
COPY --from=build --chown=65532:65532 /web/.next/standalone ./
COPY --from=build --chown=65532:65532 /web/.next/static ./.next/static
USER 65532:65532
EXPOSE 3000
CMD ["server.js"]
