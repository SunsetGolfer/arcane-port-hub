import os
import re
import socket
import time
import requests
from flask import Flask, render_template_string, jsonify, request
import docker

app = Flask(__name__)

# Initialize Docker client (connects via mounted docker.sock)
try:
    docker_client = docker.from_env()
except Exception as e:
    print(f"Warning: Could not connect to Docker daemon: {e}")
    docker_client = None

# Known service descriptions or patterns
SERVICE_DESCRIPTIONS = {
    "arcane": "Modern Docker management and container deployment dashboard.",
    "homarr": "Sleek, customizable dashboard for your homelab and services.",
    "portainer": "Powerful container management and orchestration UI.",
    "blocky": "Fast and lightweight DNS proxy and ad-blocker for local networks.",
    "mariadb": "Relational database server for web apps and backend services.",
    "adminer": "Database management tool in a single PHP script.",
    "dashy": "Highly customizable self-hosted landing page / dashboard.",
    "uptime-kuma": "Self-hosted monitoring tool for uptime and services status.",
    "mosquitto": "MQTT message broker for IoT and home automation.",
    "redis": "In-memory data store used as cache, message broker, and database.",
    "glances": "Cross-platform system monitoring tool.",
    "fr24feed": "Flightradar24 feeder container for ADS-B tracking.",
    "ultrafeeder": "High-performance multi-network ADS-B flight tracking feeder.",
    "codimd": "Collaborative markdown notes and documentation platform.",
    "termix": "Web-based terminal interface for managing servers.",
    "node64": "Node network service node application.",
    "freellmapi": "Free LLM API proxy and gateway service.",
    "godoxy": "Modern reverse proxy and routing manager.",
    "socket-proxy": "Secure security proxy for Docker socket access.",
    "beszel-agent": "Lightweight server resource monitoring agent."
}

def get_app_description(name, image, ports):
    name_lower = name.lower()
    image_lower = image.lower()
    
    for key, desc in SERVICE_DESCRIPTIONS.items():
        if key in name_lower or key in image_lower:
            return desc
            
    # Generic intelligent description based on ports/name
    if any(p in [80, 443, 3000, 3001, 8080, 8081, 7575, 3552, 9000] for p in ports):
        return f"Web application / Dashboard service ({name})."
    if any(p in [3306, 5432, 6379] for p in ports):
        return f"Database / Cache backend service ({name})."
    if 53 in ports:
        return "DNS resolution / Networking service."
        
    return f"Containerized application service ({name})."

def scan_host_services():
    services = []
    seen_ports = set()
    
    # 1. Inspect Docker containers if available
    if docker_client:
        try:
            for container in docker_client.containers.list():
                c_name = container.name
                c_image = container.image.tags[0] if container.image.tags else container.image.id
                c_status = container.status
                
                # Extract published host ports
                ports = []
                port_bindings = container.attrs.get('NetworkSettings', {}).get('Ports', {}) or {}
                for container_port, bindings in port_bindings.items():
                    if bindings:
                        for b in bindings:
                            host_port = b.get('HostPort')
                            if host_port:
                                try:
                                    hp = int(host_port)
                                    ports.append(hp)
                                    seen_ports.add(hp)
                                except ValueError:
                                    pass
                
                # If no explicit host ports bound, check exposed ports or network IP
                if not ports:
                    # Fallback check container ports
                    exposed = container.attrs.get('Config', {}).get('ExposedPorts', {}) or {}
                    for ep in exposed.keys():
                        try:
                            p_num = int(ep.split('/')[0])
                            # Check if listening on host via netstat / ss or active tcp
                        except:
                            pass

                desc = get_app_description(c_name, c_image, ports)
                
                # Determine primary URL
                primary_port = ports[0] if ports else None
                url = f"http://{request.host.split(':')[0]}:{primary_port}" if primary_port else "#"
                
                services.append({
                    "name": c_name,
                    "type": "docker",
                    "image": c_image,
                    "status": c_status,
                    "ports": ports,
                    "description": desc,
                    "url": url if primary_port else ""
                })
        except Exception as e:
            print(f"Error inspecting docker containers: {e}")

    # 2. Scan common active listening ports on host via ss / netstat
    try:
        import subprocess
        res = subprocess.run(["ss", "-tlnp"], capture_output=True, text=True)
        for line in res.stdout.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 4:
                local_addr = parts[3]
                if ":" in local_addr:
                    port_str = local_addr.rsplit(":", 1)[1]
                    try:
                        port = int(port_str)
                        if port not in seen_ports and port < 50000:
                            # Check process name if available
                            proc_name = "unknown"
                            if "users:((" in line:
                                match = re.search(r'\((".*?",)', line)
                                if match:
                                    proc_name = match.group(1).strip('"(),')
                            
                            services.append({
                                "name": f"{proc_name} (Port {port})",
                                "type": "system",
                                "image": proc_name,
                                "status": "listening",
                                "ports": [port],
                                "description": f"Active system service listening on port {port}.",
                                "url": f"http://{request.host.split(':')[0]}:{port}" if port in [80, 443, 8080, 3000, 3552, 7575, 8081, 9000, 9001, 8088] else ""
                            })
                            seen_ports.add(port)
                    except ValueError:
                        pass
    except Exception as e:
        print(f"Error scanning system ports: {e}")

    return services

@app.route("/")
def index():
    html = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Arcane App Hub & Port Dashboard</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
</head>
<body class="bg-slate-950 text-slate-100 min-h-screen">
    <div class="max-w-7xl mx-auto px-4 py-8">
        <!-- Header -->
        <header class="flex flex-col md:flex-row justify-between items-center mb-10 pb-6 border-b border-slate-800">
            <div>
                <div class="flex items-center space-x-3">
                    <div class="bg-indigo-600 p-3 rounded-xl shadow-lg shadow-indigo-500/30">
                        <i class="fa-solid fa-compass text-2xl text-white"></i>
                    </div>
                    <div>
                        <h1 class="text-3xl font-extrabold tracking-tight text-white">Arcane App Hub</h1>
                        <p class="text-slate-400 text-sm mt-1">Dynamic port scanner & application discovery for Arcane environments</p>
                    </div>
                </div>
            </div>
            <div class="mt-4 md:mt-0 flex items-center space-x-3">
                <button onclick="location.reload()" class="bg-slate-800 hover:bg-slate-700 text-slate-200 px-4 py-2 rounded-lg text-sm font-medium transition flex items-center space-x-2 border border-slate-700 shadow">
                    <i class="fa-solid fa-rotate"></i>
                    <span>Refresh Services</span>
                </button>
                <a href="http://localhost:3552" target="_blank" class="bg-indigo-600 hover:bg-indigo-500 text-white px-4 py-2 rounded-lg text-sm font-medium transition flex items-center space-x-2 shadow-lg shadow-indigo-600/30">
                    <i class="fa-solid fa-layer-group"></i>
                    <span>Open Arcane Manager</span>
                </a>
            </div>
        </header>

        <!-- Stats Overview -->
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-6 mb-10">
            <div class="bg-slate-900/80 border border-slate-800 rounded-2xl p-5 shadow-xl backdrop-blur">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-xs uppercase tracking-wider font-semibold text-slate-400">Total Services</p>
                        <h3 id="stat-total" class="text-3xl font-bold mt-1 text-indigo-400">-</h3>
                    </div>
                    <div class="bg-indigo-500/10 p-3 rounded-xl text-indigo-400">
                        <i class="fa-solid fa-server text-xl"></i>
                    </div>
                </div>
            </div>
            <div class="bg-slate-900/80 border border-slate-800 rounded-2xl p-5 shadow-xl backdrop-blur">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-xs uppercase tracking-wider font-semibold text-slate-400">Active / Running</p>
                        <h3 id="stat-running" class="text-3xl font-bold mt-1 text-emerald-400">-</h3>
                    </div>
                    <div class="bg-emerald-500/10 p-3 rounded-xl text-emerald-400">
                        <i class="fa-solid fa-circle-check text-xl"></i>
                    </div>
                </div>
            </div>
            <div class="bg-slate-900/80 border border-slate-800 rounded-2xl p-5 shadow-xl backdrop-blur">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-xs uppercase tracking-wider font-semibold text-slate-400">Published Ports</p>
                        <h3 id="stat-ports" class="text-3xl font-bold mt-1 text-cyan-400">-</h3>
                    </div>
                    <div class="bg-cyan-500/10 p-3 rounded-xl text-cyan-400">
                        <i class="fa-solid fa-network-wired text-xl"></i>
                    </div>
                </div>
            </div>
        </div>

        <!-- Search & Filter -->
        <div class="mb-8 flex flex-col sm:flex-row gap-4">
            <div class="relative flex-1">
                <span class="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none text-slate-400">
                    <i class="fa-solid fa-magnifying-glass"></i>
                </span>
                <input type="text" id="search-input" placeholder="Search apps by name, port or description..." class="w-full bg-slate-900 border border-slate-800 rounded-xl pl-11 pr-4 py-3 text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500 transition shadow-inner">
            </div>
        </div>

        <!-- App Grid -->
        <div id="app-grid" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            <!-- Loading State -->
            <div class="col-span-full text-center py-20 text-slate-400">
                <i class="fa-solid fa-spinner fa-spin text-4xl text-indigo-500 mb-4"></i>
                <p class="text-lg font-medium">Scanning host ports & discovering Arcane applications...</p>
            </div>
        </div>
    </div>

    <script>
        let allServices = [];

        async function fetchServices() {
            try {
                const res = await fetch('/api/services');
                allServices = await res.json();
                renderServices(allServices);
                updateStats(allServices);
            } catch (err) {
                console.error("Failed to load services:", err);
                document.getElementById('app-grid').innerHTML = `
                    <div class="col-span-full text-center py-20 text-rose-400 bg-slate-900/50 border border-rose-900/50 rounded-2xl">
                        <i class="fa-solid fa-triangle-exclamation text-4xl mb-3"></i>
                        <p class="text-lg font-semibold">Failed to load services</p>
                        <p class="text-sm text-slate-400 mt-1">Make sure the Docker socket is mounted correctly.</p>
                    </div>
                `;
            }
        }

        function updateStats(services) {
            document.getElementById('stat-total').innerText = services.length;
            const running = services.filter(s => s.status === 'running' || s.status === 'listening').length;
            document.getElementById('stat-running').innerText = running;
            const totalPorts = services.reduce((acc, s) => acc + s.ports.length, 0);
            document.getElementById('stat-ports').innerText = totalPorts;
        }

        function renderServices(services) {
            const grid = document.getElementById('app-grid');
            if (services.length === 0) {
                grid.innerHTML = `
                    <div class="col-span-full text-center py-20 text-slate-400">
                        <i class="fa-solid fa-box-open text-4xl mb-3"></i>
                        <p class="text-lg font-medium">No services or open ports found.</p>
                    </div>
                `;
                return;
            }

            const currentHost = window.location.hostname;

            grid.innerHTML = services.map(service => {
                const portsBadges = service.ports.map(p => `<span class="bg-indigo-500/10 border border-indigo-500/20 text-indigo-300 px-2.5 py-1 rounded-lg text-xs font-mono font-semibold">Port ${p}</span>`).join(' ');
                
                let actionBtn = '';
                if (service.url && service.ports.length > 0) {
                    const port = service.ports[0];
                    const appUrl = `http://${currentHost}:${port}`;
                    actionBtn = `
                        <a href="${appUrl}" target="_blank" class="flex-1 bg-indigo-600 hover:bg-indigo-500 text-white py-2.5 px-4 rounded-xl text-sm font-semibold text-center transition flex items-center justify-center space-x-2 shadow-lg shadow-indigo-600/20">
                            <i class="fa-solid fa-arrow-up-right-from-square text-xs"></i>
                            <span>Open App</span>
                        </a>
                    `;
                } else {
                    actionBtn = `
                        <div class="flex-1 bg-slate-800 text-slate-400 py-2.5 px-4 rounded-xl text-sm font-semibold text-center flex items-center justify-center space-x-2 cursor-not-allowed">
                            <i class="fa-solid fa-ban text-xs"></i>
                            <span>No Web UI</span>
                        </div>
                    `;
                }

                const statusColor = (service.status === 'running' || service.status === 'listening') ? 'bg-emerald-500' : 'bg-amber-500';

                return `
                    <div class="bg-slate-900/90 border border-slate-800/80 hover:border-slate-700 rounded-2xl p-6 shadow-xl flex flex-col justify-between transition-all duration-300 hover:-translate-y-1">
                        <div>
                            <div class="flex items-start justify-between mb-4">
                                <div class="flex items-center space-x-3">
                                    <div class="w-10 h-10 rounded-xl bg-slate-800 border border-slate-700 flex items-center justify-center text-indigo-400 font-bold text-lg shadow">
                                        <i class="fa-solid ${service.type === 'docker' ? 'fa-box' : 'fa-network-wired'}"></i>
                                    </div>
                                    <div>
                                        <h3 class="font-bold text-lg text-white truncate max-w-[200px]" title="${service.name}">${service.name}</h3>
                                        <span class="text-xs text-slate-400 truncate block max-w-[200px]" title="${service.image || service.type}">${service.image || service.type}</span>
                                    </div>
                                </div>
                                <div class="flex items-center space-x-1.5 bg-slate-800/80 border border-slate-700/60 px-2.5 py-1 rounded-full text-xs font-medium text-slate-300">
                                    <span class="w-2 h-2 rounded-full ${statusColor} animate-pulse"></span>
                                    <span class="capitalize">${service.status}</span>
                                </div>
                            </div>
                            <p class="text-slate-300 text-sm mb-5 leading-relaxed">${service.description}</p>
                        </div>
                        <div>
                            <div class="flex flex-wrap gap-1.5 mb-5">
                                ${portsBadges || '<span class="text-slate-500 text-xs italic">No exposed ports</span>'}
                            </div>
                            <div class="flex space-x-3 pt-4 border-t border-slate-800/80">
                                ${actionBtn}
                            </div>
                        </div>
                    </div>
                `;
            }).join('');
        }

        document.getElementById('search-input').addEventListener('input', (e) => {
            const query = e.target.value.toLowerCase();
            const filtered = allServices.filter(s => 
                s.name.toLowerCase().includes(query) ||
                s.description.toLowerCase().includes(query) ||
                s.ports.some(p => p.toString().includes(query)) ||
                (s.image && s.image.toLowerCase().includes(query))
            );
            renderServices(filtered);
        });

        fetchServices();
        // Auto refresh every 30 seconds
        setInterval(fetchServices, 30000);
    </script>
</body>
</html>
    """
    return render_template_string(html)

@app.route("/api/services")
def api_services():
    services = scan_host_services()
    return jsonify(services)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=3553)
