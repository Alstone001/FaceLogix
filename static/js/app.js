document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const camStartBtn = document.getElementById('camStartBtn');
    const camStopBtn = document.getElementById('camStopBtn');
    const videoFeed = document.getElementById('videoFeed');
    const camPlaceholder = document.getElementById('camPlaceholder');
    const scannerLine = document.getElementById('scannerLine');
    const camStatusBadge = document.getElementById('camStatusBadge');
    
    const attendanceTableBody = document.getElementById('attendanceTableBody');
    const searchInput = document.getElementById('searchInput');
    const todayCount = document.getElementById('todayCount');
    const lastLoginName = document.getElementById('lastLoginName');
    
    // Modal Elements
    const registerModal = document.getElementById('registerModal');
    const openRegisterBtn = document.getElementById('openRegisterBtn');
    const closeRegisterBtn = document.getElementById('closeRegisterBtn');
    const cancelRegisterBtn = document.getElementById('cancelRegisterBtn');
    const registerForm = document.getElementById('registerForm');
    const submitRegisterBtn = document.getElementById('submitRegisterBtn');
    const regStatus = document.getElementById('regStatus');
    
    // File Input Elements
    const regImage = document.getElementById('regImage');
    const filePreviewContainer = document.getElementById('filePreviewContainer');
    const filePreview = document.getElementById('filePreview');
    const removeFileBtn = document.getElementById('removeFileBtn');
    const dropzone = document.getElementById('dropzone');

    let allRecords = [];
    let myChart = null;
    let showingAll = false;


    // --- Chart.js Setup ---
    const ctx = document.getElementById('attendanceChart').getContext('2d');
    const initChart = () => {
        myChart = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN'],
                datasets: [
                    {
                        label: 'Present',
                        data: [65, 80, 55, 90, 100, 75, 85],
                        backgroundColor: '#34d399', // Emerald 400
                        borderWidth: 0,
                        barThickness: 35,
                        borderRadius: { bottomLeft: 4, bottomRight: 4, topLeft: 0, topRight: 0 }
                    },
                    {
                        label: 'Absent',
                        data: [35, 20, 45, 10, 0, 25, 15],
                        backgroundColor: '#27272a', // zinc 800
                        borderWidth: 0,
                        barThickness: 35,
                        borderRadius: { bottomLeft: 0, bottomRight: 0, topLeft: 4, topRight: 4 }
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: {
                        stacked: true,
                        grid: { display: false, drawBorder: false },
                        ticks: { color: '#71717a', font: { size: 10, weight: 'bold' } }
                    },
                    y: {
                        stacked: true,
                        display: false,
                        grid: { display: false, drawBorder: false }
                    }
                },
                plugins: {
                    legend: { display: false },
                    tooltip: { enabled: false }
                }
            }
        });
    };
    initChart();

    // --- Camera Controls ---
    const updateCamUI = (isActive) => {
        const camContainer = document.getElementById('camContainer');
        if (isActive) {
            // Set active styles
            camStartBtn.className = "px-4 py-1 rounded text-[10px] font-bold transition-all duration-300 bg-emerald-400 text-black shadow-[0_0_10px_rgba(52,211,153,0.3)] hover:opacity-80";
            camStopBtn.className = "px-4 py-1 rounded text-[10px] font-bold transition-all duration-300 text-zinc-500 hover:text-white";
            
            if (camContainer) {
                camContainer.classList.add('border-emerald-500/30', 'shadow-[0_0_40px_rgba(52,211,153,0.15)]');
                camContainer.classList.remove('border-white/5');
            }

            // Show feed
            videoFeed.src = "/video_feed?" + new Date().getTime(); // cache bust
            videoFeed.classList.remove('hidden');
            camPlaceholder.classList.add('hidden');
            scannerLine.classList.remove('hidden');
            document.querySelectorAll('.scanner-corners').forEach(el => el.classList.remove('hidden'));
            
            // Badge
            camStatusBadge.className = "flex items-center text-[10px] font-bold px-3 py-1.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 uppercase tracking-wider";
            camStatusBadge.innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-emerald-400 mr-2 animate-pulse shadow-[0_0_8px_rgba(52,211,153,0.8)]"></span> Active`;
        } else {
            // Set inactive styles
            camStopBtn.className = "px-4 py-1 rounded text-[10px] font-bold transition-all duration-300 bg-zinc-700 text-white shadow-md";
            camStartBtn.className = "px-4 py-1 rounded text-[10px] font-bold transition-all duration-300 text-zinc-500 hover:text-white";
            
            if (camContainer) {
                camContainer.classList.remove('border-emerald-500/30', 'shadow-[0_0_40px_rgba(52,211,153,0.15)]');
                camContainer.classList.add('border-white/5');
            }

            // Hide feed
            videoFeed.src = "";
            videoFeed.classList.add('hidden');
            camPlaceholder.classList.remove('hidden');
            scannerLine.classList.add('hidden');
            document.querySelectorAll('.scanner-corners').forEach(el => el.classList.add('hidden'));
            
            // Badge
            camStatusBadge.className = "flex items-center text-[10px] font-bold px-3 py-1.5 rounded bg-amber-500/10 text-amber-500 border border-amber-500/20 uppercase tracking-wider";
            camStatusBadge.innerHTML = `<span class="w-1.5 h-1.5 rounded-full bg-amber-500 mr-2"></span> Idle`;
        }
    };

    // Check Initial Status
    fetch('/api/camera/status').then(r => r.json()).then(data => updateCamUI(data.active));

    camStartBtn.addEventListener('click', () => {
        fetch('/api/camera/start', { method: 'POST' })
            .then(r => r.json())
            .then(() => updateCamUI(true));
    });

    camStopBtn.addEventListener('click', () => {
        fetch('/api/camera/stop', { method: 'POST' })
            .then(r => r.json())
            .then(() => updateCamUI(false));
    });

    // --- UI Helper: Avatar Generator ---
    const getAvatarImage = (name) => {
        return `https://ui-avatars.com/api/?name=${name}&background=1a1a1a&color=a1a1aa&size=100`;
    };

    // --- Table Data & Dashboard Fetching ---
    const fetchAttendance = async () => {
        try {
            const endpoint = showingAll ? '/api/all-attendance' : '/api/attendance';
            const res = await fetch(endpoint);
            const data = await res.json();
            allRecords = data;
            renderTable(data);
        } catch (err) {
            console.error("Error fetching attendance", err);
        }
    };

    // Fetch dashboard stats from backend API
    const fetchDashboard = async () => {
        try {
            const res = await fetch('/api/dashboard');
            const data = await res.json();
            // Update count of last person today
            if (todayCount) todayCount.innerText = data.last_person_today_count;
            // Update Last Recognized Person
            if (lastLoginName) lastLoginName.innerText = data.last_person !== '-' ? data.last_person : 'None yet';
            
            const rateEl = document.getElementById('attendanceRate');
            if (rateEl) rateEl.innerText = `${data.attendance_rate !== undefined ? data.attendance_rate : 0}%`;

            // Update chart if it exists
            if (myChart && data.weekly_data) {
                const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
                const presentData = days.map(day => data.weekly_data[day] || 0);
                myChart.data.datasets[0].data = presentData;
                
                // Calculate absent based on total registered, but only up to today
                const totalReg = data.total_registered || 0;
                const currentDayIndex = new Date().getDay() === 0 ? 6 : new Date().getDay() - 1; // 0=Mon, ... 6=Sun
                myChart.data.datasets[1].data = presentData.map((present, idx) => {
                    if (idx > currentDayIndex) return 0; // future days
                    return Math.max(0, totalReg - present);
                });
                
                myChart.update();
            }
        } catch (err) {
            console.error("Error fetching dashboard", err);
        }
    };

    const renderTable = (data) => {
        attendanceTableBody.innerHTML = '';
        if (data.length === 0) {
            attendanceTableBody.innerHTML = `<div class="p-8 text-center text-zinc-500 text-sm font-medium tracking-widest uppercase">No records found.</div>`;
            return;
        }

        const searchTerm = searchInput.value.toLowerCase();
        const filtered = data.filter(r => r.Name.toLowerCase().includes(searchTerm));

        filtered.forEach((record, idx) => {
            const row = document.createElement('div');
            const isLatest = idx === 0;
            
            // Hover effect and styling for each row
            const baseClasses = "flex items-center justify-between p-3 border-b border-white/5 transition-colors hover:bg-white/5 group cursor-pointer";
            row.className = baseClasses;
            row.style.animationDelay = `${idx * 0.05}s`;
            
            const avatarImg = getAvatarImage(record.Name);

            row.innerHTML = `
                <div class="flex items-center space-x-3">
                    <div class="relative">
                        <img src="${avatarImg}" class="w-10 h-10 rounded shadow-md grayscale group-hover:grayscale-0 transition-all border border-white/5 group-hover:border-emerald-500/50">
                        ${isLatest ? '<div class="absolute -top-1 -right-1 w-2.5 h-2.5 bg-emerald-400 rounded-full border-2 border-[#181a1b] shadow-[0_0_5px_rgba(52,211,153,0.8)] animate-pulse"></div>' : ''}
                    </div>
                    <div>
                        <h4 class="text-white font-bold text-sm tracking-tight group-hover:text-emerald-400 transition-colors">${record.Name}</h4>
                        <p class="text-[10px] text-zinc-500 font-medium tracking-widest uppercase mt-0.5">${record.Date} - ${record.Time}</p>
                    </div>
                </div>
            `;
            attendanceTableBody.appendChild(row);
        });
    };

    // Poll attendance table and dashboard every 3 seconds
    setInterval(fetchAttendance, 3000);
    setInterval(fetchDashboard, 3000);
    fetchAttendance();
    fetchDashboard();

    const viewAllBtn = document.getElementById('viewAllBtn');
    if (viewAllBtn) {
        viewAllBtn.addEventListener('click', () => {
            showingAll = true;
            fetchAttendance();
            document.getElementById('viewAllContainer').classList.add('hidden');
        });
    }

    // Search Filter
    searchInput.addEventListener('input', () => renderTable(allRecords));

    // --- Modal Logic ---
    const toggleModal = (show) => {
        if (show) {
            registerModal.classList.remove('hidden');
            setTimeout(() => {
                registerModal.classList.remove('opacity-0');
                registerModal.firstElementChild.classList.remove('scale-95', 'opacity-0');
            }, 10);
        } else {
            registerModal.classList.add('opacity-0');
            registerModal.firstElementChild.classList.add('scale-95', 'opacity-0');
            setTimeout(() => {
                registerModal.classList.add('hidden');
                resetForm();
            }, 300);
        }
    };

    openRegisterBtn.addEventListener('click', () => toggleModal(true));
    closeRegisterBtn.addEventListener('click', () => toggleModal(false));
    cancelRegisterBtn.addEventListener('click', () => toggleModal(false));

    // File Upload Preview Logic
    regImage.addEventListener('change', function(e) {
        if (this.files && this.files[0]) {
            const reader = new FileReader();
            reader.onload = function(e) {
                filePreview.src = e.target.result;
                filePreviewContainer.classList.remove('hidden');
                dropzone.classList.add('hidden');
            }
            reader.readAsDataURL(this.files[0]);
        }
    });

    removeFileBtn.addEventListener('click', () => {
        regImage.value = '';
        filePreviewContainer.classList.add('hidden');
        dropzone.classList.remove('hidden');
    });

    const resetForm = () => {
        registerForm.reset();
        filePreviewContainer.classList.add('hidden');
        dropzone.classList.remove('hidden');
        regStatus.classList.add('hidden');
    };

    const showStatus = (msg, isError) => {
        regStatus.innerText = msg;
        regStatus.classList.remove('hidden');
        if (isError) {
            regStatus.classList.replace('bg-green-100', 'bg-red-100');
            regStatus.classList.replace('text-green-700', 'text-red-700');
        } else {
            regStatus.classList.add('bg-green-100', 'text-green-700');
            regStatus.classList.remove('bg-red-100', 'text-red-700');
        }
    };

    // Form Submission
    registerForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        submitRegisterBtn.disabled = true;
        submitRegisterBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin mr-2"></i> Saving...';
        
        const fd = new FormData();
        fd.append('name', document.getElementById('regName').value);
        fd.append('image', regImage.files[0]);

        try {
            const res = await fetch('/api/register', { method: 'POST', body: fd });
            const data = await res.json();
            
            if (!res.ok) throw new Error(data.error || "Failed to register");
            
            showStatus(data.message, false);
            setTimeout(() => toggleModal(false), 1500);
            
        } catch (error) {
            showStatus(error.message, true);
            submitRegisterBtn.disabled = false;
            submitRegisterBtn.innerHTML = '<i class="fa-solid fa-check mr-2"></i> Confirm';
        }
    });
});
