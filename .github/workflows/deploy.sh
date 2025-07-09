#!/bin/bash
set -euo pipefail

# Script deployment untuk aplikasi Django
# Usage: ./deploy.sh <image_tag> <container_name>

IMAGE_TAG="$1"
CONTAINER_NAME="$2"
ENV_FILE="/opt/app/.env"
BACKUP_DIR="/opt/app/backups"
LOG_FILE="/opt/app/deployment.log"

# Function untuk logging
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

# Function untuk backup versi sebelumnya
backup_previous_version() {
    if docker ps -q -f name="${CONTAINER_NAME}" | grep -q .; then
        CURRENT_IMAGE=$(docker inspect "${CONTAINER_NAME}" --format='{{.Config.Image}}')
        if [ -n "$CURRENT_IMAGE" ]; then
            mkdir -p "$BACKUP_DIR"
            echo "$CURRENT_IMAGE" > "${BACKUP_DIR}/previous_image.txt"
            echo "$CURRENT_IMAGE" > "/opt/app/previous_image.txt"
            log "Backed up previous image: $CURRENT_IMAGE"
        fi
    fi
}

# Function untuk health check
health_check() {
    local max_attempts=30
    local attempt=1
    
    log "Performing health check..."
    
    while [ $attempt -le $max_attempts ]; do
        if curl -f http://localhost:8000/health/ 2>/dev/null; then
            log "✅ Health check passed!"
            return 0
        fi
        
        log "Health check attempt $attempt/$max_attempts failed, retrying in 2 seconds..."
        sleep 2
        ((attempt++))
    done
    
    log "❌ Health check failed after $max_attempts attempts"
    docker logs "${CONTAINER_NAME}" --tail 50 | tee -a "$LOG_FILE"
    return 1
}

# Main deployment process
main() {
    log "🚀 Starting deployment with image: ${IMAGE_TAG}"
    
    # Backup current version
    backup_previous_version
    
    # Pull new image
    log "📥 Pulling new Docker image..."
    if ! docker pull "${IMAGE_TAG}"; then
        log "❌ Failed to pull image"
        exit 1
    fi
    
    # Stop and remove old container
    log "🛑 Stopping old container..."
    if docker ps -q -f name="${CONTAINER_NAME}" | grep -q .; then
        docker stop "${CONTAINER_NAME}" || true
        log "Stopped container: ${CONTAINER_NAME}"
    fi
    
    if docker ps -aq -f name="${CONTAINER_NAME}" | grep -q .; then
        docker rm "${CONTAINER_NAME}" || true
        log "Removed container: ${CONTAINER_NAME}"
    fi
    
    # Start new container
    log "🔄 Starting new container..."
    if ! docker run -d --name "${CONTAINER_NAME}" \
        --restart unless-stopped \
        -p 8000:8000 \
        --env-file "${ENV_FILE}" \
        "${IMAGE_TAG}"; then
        log "❌ Failed to start new container"
        exit 1
    fi
    
    log "✅ Container started successfully"
    
    # Wait a moment for container to initialize
    sleep 5
    
    # Health check
    if health_check; then
        log "🎉 Deployment completed successfully!"
        
        # Update current image tracking
        echo "$IMAGE_TAG" > "/opt/app/current_image.txt"
        
        # Clean up old backups (keep last 5)
        find "$BACKUP_DIR" -name "previous_image_*.txt" -type f | sort | head -n -5 | xargs -r rm
        
        return 0
    else
        log "❌ Health check failed, deployment failed"
        
        # Show container logs for debugging
        log "Container logs:"
        docker logs "${CONTAINER_NAME}" --tail 100 | tee -a "$LOG_FILE"
        
        return 1
    fi
}

# Validate arguments
if [ $# -ne 2 ]; then
    echo "Usage: $0 <image_tag> <container_name>"
    exit 1
fi

# Check if required files exist
if [ ! -f "$ENV_FILE" ]; then
    log "❌ Environment file not found: $ENV_FILE"
    exit 1
fi

# Ensure log directory exists
mkdir -p "$(dirname "$LOG_FILE")"
mkdir -p "$BACKUP_DIR"

# Run main deployment
main "$@" 