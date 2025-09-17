FROM nginx:alpine

WORKDIR /usr/share/nginx/html

# Copy HTML file
COPY index.html .

# Copy nginx configuration
COPY nginx.conf /etc/nginx/nginx.conf

# Expose port
EXPOSE 3000

# Start nginx
CMD ["nginx", "-g", "daemon off;"]