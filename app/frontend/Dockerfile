# Image of the Shopping Detective web pages: nginx with static files, no Python.
# Build from the repository root:  docker build -t shopping-web app/frontend
# Run:  docker run -p 8080:80 -e API_BASE=http://localhost:8000 shopping-web
# The API must allow this page's address in its CORS origins.

FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --chmod=755 api-base.sh /docker-entrypoint.d/40-api-base.sh
COPY pages/page.html /usr/share/nginx/html/index.html
COPY static /usr/share/nginx/html/static

EXPOSE 80
