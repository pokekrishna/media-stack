#!/bin/bash

# Power Status Monitor Script for Media Server
# Usage: ./power-status.sh or ssh media 'bash -s' < power-status.sh

echo "========================================="
echo "    MEDIA SERVER POWER STATUS"
echo "========================================="
echo "Date: $(date)"
echo ""

# Check if power supply directory exists
if [ ! -d "/sys/class/power_supply" ]; then
    echo "❌ Error: Power supply information not available"
    exit 1
fi

# Function to get AC adapter status
get_ac_status() {
    local ac_online=""
    local ac_found=false
    
    for adapter in /sys/class/power_supply/A{C,DP}*; do
        if [ -f "$adapter/online" ]; then
            ac_online=$(cat "$adapter/online" 2>/dev/null)
            ac_found=true
            break
        fi
    done
    
    if [ "$ac_found" = true ]; then
        if [ "$ac_online" = "1" ]; then
            echo "🔌 AC Adapter: CONNECTED"
        else
            echo "🔋 AC Adapter: DISCONNECTED"
        fi
    else
        echo "❓ AC Adapter: STATUS UNKNOWN"
    fi
}

# Function to get battery information
get_battery_info() {
    local battery_found=false
    
    for battery in /sys/class/power_supply/BAT*; do
        if [ -d "$battery" ]; then
            battery_found=true
            local bat_name=$(basename "$battery")
            
            echo ""
            echo "🔋 Battery ($bat_name):"
            
            # Battery status
            if [ -f "$battery/status" ]; then
                local status=$(cat "$battery/status" 2>/dev/null)
                case "$status" in
                    "Charging")
                        echo "   Status: ⚡ $status"
                        ;;
                    "Discharging")
                        echo "   Status: 🔽 $status"
                        ;;
                    "Not charging"|"Full")
                        echo "   Status: ✅ $status"
                        ;;
                    *)
                        echo "   Status: ❓ $status"
                        ;;
                esac
            fi
            
            # Battery capacity
            if [ -f "$battery/capacity" ]; then
                local capacity=$(cat "$battery/capacity" 2>/dev/null)
                if [ -n "$capacity" ]; then
                    if [ "$capacity" -ge 80 ]; then
                        echo "   Capacity: 🟢 ${capacity}%"
                    elif [ "$capacity" -ge 50 ]; then
                        echo "   Capacity: 🟡 ${capacity}%"
                    elif [ "$capacity" -ge 20 ]; then
                        echo "   Capacity: 🟠 ${capacity}%"
                    else
                        echo "   Capacity: 🔴 ${capacity}%"
                    fi
                fi
            fi
            
            # Battery health
            if [ -f "$battery/health" ]; then
                local health=$(cat "$battery/health" 2>/dev/null)
                echo "   Health: $health"
            fi
            
            # Time remaining (if available)
            if [ -f "$battery/time_to_empty_now" ]; then
                local time_empty=$(cat "$battery/time_to_empty_now" 2>/dev/null)
                if [ -n "$time_empty" ] && [ "$time_empty" != "0" ]; then
                    local hours=$((time_empty / 3600))
                    local minutes=$(((time_empty % 3600) / 60))
                    echo "   Time remaining: ${hours}h ${minutes}m"
                fi
            fi
            
            # Power consumption (if available)
            if [ -f "$battery/power_now" ]; then
                local power_now=$(cat "$battery/power_now" 2>/dev/null)
                if [ -n "$power_now" ] && [ "$power_now" != "0" ]; then
                    local power_watts=$((power_now / 1000000))
                    echo "   Power draw: ${power_watts}W"
                fi
            fi
        fi
    done
    
    if [ "$battery_found" = false ]; then
        echo ""
        echo "❌ No battery found"
    fi
}

# Function to get additional power information
get_additional_info() {
    echo ""
    echo "📊 Additional Information:"
    
    # Check if running on battery
    local on_battery=false
    for adapter in /sys/class/power_supply/A{C,DP}*; do
        if [ -f "$adapter/online" ]; then
            local ac_online=$(cat "$adapter/online" 2>/dev/null)
            if [ "$ac_online" != "1" ]; then
                on_battery=true
            fi
        fi
    done
    
    if [ "$on_battery" = true ]; then
        echo "   Power source: 🔋 Battery"
    else
        echo "   Power source: 🔌 AC Power"
    fi
    
    # System uptime
    if [ -f "/proc/uptime" ]; then
        local uptime_seconds=$(cut -d. -f1 /proc/uptime)
        local days=$((uptime_seconds / 86400))
        local hours=$(((uptime_seconds % 86400) / 3600))
        local minutes=$(((uptime_seconds % 3600) / 60))
        echo "   Uptime: ${days}d ${hours}h ${minutes}m"
    fi
    
    # Load average
    if [ -f "/proc/loadavg" ]; then
        local load=$(cut -d' ' -f1-3 /proc/loadavg)
        echo "   Load average: $load"
    fi

    echo ""
    echo 'ℹ️ Battery Information:'
    for prop in status capacity capacity_level current_now charge_now charge_full charge_full_design voltage_now cycle_count technology manufacturer; do
        echo -n "   $prop: "
        cat /sys/class/power_supply/BAT1/$prop 2>/dev/null || echo 'N/A'
    done
}

# Main execution
get_ac_status
get_battery_info
get_additional_info

echo ""
echo "========================================="