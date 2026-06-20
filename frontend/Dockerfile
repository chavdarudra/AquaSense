# Stage 1: Build React static bundle
FROM node:20-alpine as builder

WORKDIR /app

# Copy package descriptors and install dependencies
COPY package.json ./
RUN npm install

# Copy source and compile
COPY . .
RUN npm run build

# Stage 2: Serve using Nginx
FROM nginx:alpine

# Copy static assets to Nginx html root
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy custom nginx configuration if needed, otherwise default config is fine
EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
