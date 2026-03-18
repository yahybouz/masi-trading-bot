# ============================================================
# MASI Trading Bot - Frontend Dockerfile
# Multi-stage build: Node build → Nginx serve
# ============================================================

# ---- Stage 1: Build ----
FROM node:20-alpine AS builder

LABEL maintainer="Agent UI/UX <uiux@masi-bot.ai>"
LABEL description="MASI Trading Bot Frontend - React + TypeScript + TailwindCSS"

WORKDIR /app

# Copy package files first for better layer caching
COPY package.json package-lock.json* ./

# Install dependencies (ci for reproducible builds)
RUN npm ci --frozen-lockfile

# Copy source code
COPY . .

# Build for production
RUN npm run build

# ---- Stage 2: Serve ----
FROM nginx:1.25-alpine AS production

# Copy nginx config
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy built assets from builder
COPY --from=builder /app/dist /usr/share/nginx/html

# Set correct permissions
RUN chown -R nginx:nginx /usr/share/nginx/html && \
    chmod -R 755 /usr/share/nginx/html && \
    chown -R nginx:nginx /var/cache/nginx && \
    chown -R nginx:nginx /var/log/nginx && \
    chown -R nginx:nginx /etc/nginx/conf.d

# Use non-root nginx user
RUN touch /var/run/nginx.pid && \
    chown -R nginx:nginx /var/run/nginx.pid

USER nginx

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD wget -qO- http://localhost:80/health || exit 1

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
