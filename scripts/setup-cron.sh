#!/bin/bash

# Cron Job Setup Script for Polygon ETL
# This script helps set up automated daily ETL jobs

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running as root (for system-wide setup)
check_permissions() {
    if [ "$EUID" -eq 0 ]; then
        warning "Running as root. This will set up system-wide cron jobs."
        CRON_USER="root"
        LOG_DIR="/var/log"
    else
        info "Running as user $(whoami). This will set up user-specific cron jobs."
        CRON_USER="$(whoami)"
        LOG_DIR="$PROJECT_DIR/logs"
    fi
}

# Create necessary directories
setup_directories() {
    info "Setting up directories..."
    
    # Create logs directory
    mkdir -p "$LOG_DIR"
    
    # Create data directories
    mkdir -p "$PROJECT_DIR/data/raw"
    mkdir -p "$PROJECT_DIR/data/stage"
    
    # Make scripts executable
    chmod +x "$SCRIPT_DIR/daily-etl.sh"
    
    success "Directories created and permissions set"
}

# Validate environment file
check_environment() {
    local env_file="$PROJECT_DIR/.env"
    
    if [ ! -f "$env_file" ]; then
        error "Environment file not found: $env_file"
        echo "Please create a .env file with the following variables:"
        echo "POLYGON_API_KEY=your_api_key"
        echo "POSTGRES_HOST=localhost"
        echo "POSTGRES_PORT=5432"
        echo "POSTGRES_DB=your_db"
        echo "POSTGRES_USER=your_user"
        echo "POSTGRES_PASSWORD=your_password"
        return 1
    fi
    
    # Check for required variables
    local required_vars=("POLYGON_API_KEY" "POSTGRES_HOST" "POSTGRES_DB" "POSTGRES_USER" "POSTGRES_PASSWORD")
    local missing_vars=()
    
    for var in "${required_vars[@]}"; do
        if ! grep -q "^$var=" "$env_file"; then
            missing_vars+=("$var")
        fi
    done
    
    if [ ${#missing_vars[@]} -gt 0 ]; then
        error "Missing required environment variables in $env_file:"
        printf '%s\n' "${missing_vars[@]}"
        return 1
    fi
    
    success "Environment file validation passed"
}

# Generate cron job entry
generate_cron_entry() {
    local schedule="$1"
    local granularity="$2"
    local log_file="$LOG_DIR/polygon-etl.log"
    local script_path="$SCRIPT_DIR/daily-etl.sh"
    
    echo "$schedule $script_path $granularity >> $log_file 2>&1"
}

# Show cron schedule options
show_schedule_options() {
    echo ""
    echo "Select a schedule for your ETL job:"
    echo "1) Daily at 6:30 AM"
    echo "2) Daily at 7:00 AM (weekdays only)"
    echo "3) Daily at 8:00 AM"
    echo "4) Twice daily (6:30 AM and 2:30 PM, weekdays only)"
    echo "5) Custom schedule"
    echo "6) Skip cron setup (manual setup)"
    echo ""
}

# Get user schedule choice
get_schedule_choice() {
    while true; do
        show_schedule_options
        read -p "Enter your choice (1-6): " choice
        
        case $choice in
            1)
                CRON_SCHEDULE="30 6 * * *"
                DESCRIPTION="Daily at 6:30 AM"
                break
                ;;
            2)
                CRON_SCHEDULE="0 7 * * 1-5"
                DESCRIPTION="Daily at 7:00 AM (weekdays only)"
                break
                ;;
            3)
                CRON_SCHEDULE="0 8 * * *"
                DESCRIPTION="Daily at 8:00 AM"
                break
                ;;
            4)
                CRON_SCHEDULE="30 6,14 * * 1-5"
                DESCRIPTION="Twice daily at 6:30 AM and 2:30 PM (weekdays only)"
                break
                ;;
            5)
                echo "Enter custom cron schedule (e.g., '0 9 * * 1-5' for 9 AM weekdays):"
                read -p "Schedule: " CRON_SCHEDULE
                DESCRIPTION="Custom: $CRON_SCHEDULE"
                break
                ;;
            6)
                info "Skipping cron setup. You can manually add cron jobs later."
                return 1
                ;;
            *)
                error "Invalid choice. Please enter 1-6."
                ;;
        esac
    done
    
    return 0
}

# Get granularity choice
get_granularity_choice() {
    echo ""
    echo "Select data granularity:"
    echo "1) Daily aggregates (recommended for most use cases)"
    echo "2) Minute-level data (high frequency, large volume)"
    echo "3) Both (separate jobs)"
    echo ""
    
    while true; do
        read -p "Enter your choice (1-3): " choice
        
        case $choice in
            1)
                GRANULARITY="daily"
                break
                ;;
            2)
                GRANULARITY="minute"
                break
                ;;
            3)
                GRANULARITY="both"
                break
                ;;
            *)
                error "Invalid choice. Please enter 1-3."
                ;;
        esac
    done
}

# Install cron jobs
install_cron_jobs() {
    info "Installing cron jobs..."
    
    # Get current crontab
    local temp_cron=$(mktemp)
    crontab -l 2>/dev/null > "$temp_cron" || true
    
    # Add new cron jobs
    echo "# Polygon ETL Jobs - Installed $(date)" >> "$temp_cron"
    
    if [ "$GRANULARITY" = "both" ]; then
        local daily_entry=$(generate_cron_entry "$CRON_SCHEDULE" "daily")
        local minute_entry=$(generate_cron_entry "$CRON_SCHEDULE" "minute")
        echo "$daily_entry" >> "$temp_cron"
        echo "$minute_entry" >> "$temp_cron"
        info "Added both daily and minute granularity jobs"
    else
        local cron_entry=$(generate_cron_entry "$CRON_SCHEDULE" "$GRANULARITY")
        echo "$cron_entry" >> "$temp_cron"
        info "Added $GRANULARITY granularity job"
    fi
    
    echo "" >> "$temp_cron"
    
    # Install new crontab
    crontab "$temp_cron"
    rm "$temp_cron"
    
    success "Cron jobs installed successfully"
    info "Schedule: $DESCRIPTION"
    info "Granularity: $GRANULARITY"
}

# Set up log rotation
setup_log_rotation() {
    if [ "$CRON_USER" = "root" ]; then
        info "Setting up log rotation..."
        
        local logrotate_config="/etc/logrotate.d/polygon-etl"
        
        sudo tee "$logrotate_config" > /dev/null << EOF
/var/log/polygon-etl.log {
    daily
    rotate 30
    compress
    missingok
    notifempty
    create 644 root root
}
EOF
        
        success "Log rotation configured"
    else
        warning "Log rotation setup skipped (requires root privileges)"
        info "You may want to manually manage log rotation for: $LOG_DIR/polygon-etl.log"
    fi
}

# Show final instructions
show_final_instructions() {
    echo ""
    success "Cron job setup completed!"
    echo ""
    echo "Next steps:"
    echo "1. View your cron jobs: crontab -l"
    echo "2. Monitor logs: tail -f $LOG_DIR/polygon-etl.log"
    echo "3. Test the script manually: $SCRIPT_DIR/daily-etl.sh"
    echo ""
    echo "Useful commands:"
    echo "- Edit crontab: crontab -e"
    echo "- Remove crontab: crontab -r"
    echo "- Check cron service: sudo systemctl status cron"
    echo ""
    echo "Log files will be written to: $LOG_DIR/polygon-etl.log"
    echo ""
}

# Main function
main() {
    echo "=== Polygon ETL Cron Job Setup ==="
    echo ""
    
    # Initial checks
    check_permissions
    setup_directories
    
    if ! check_environment; then
        error "Environment setup failed. Please fix the issues and run again."
        exit 1
    fi
    
    # Get user preferences
    if get_schedule_choice && get_granularity_choice; then
        install_cron_jobs
        setup_log_rotation
        show_final_instructions
    else
        info "Cron setup cancelled or skipped."
        echo ""
        echo "To manually set up cron jobs, you can:"
        echo "1. Edit your crontab: crontab -e"
        echo "2. Add a line like: 30 6 * * * $SCRIPT_DIR/daily-etl.sh >> $LOG_DIR/polygon-etl.log 2>&1"
        echo ""
    fi
}

# Handle help
if [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ]; then
    echo "Usage: $0"
    echo ""
    echo "This script sets up automated cron jobs for the Polygon ETL pipeline."
    echo "It will guide you through the setup process interactively."
    echo ""
    echo "Prerequisites:"
    echo "- Polygon ETL package installed"
    echo "- .env file configured with API keys and database settings"
    echo "- PostgreSQL database accessible"
    echo ""
    exit 0
fi

# Run main function
main "$@"
