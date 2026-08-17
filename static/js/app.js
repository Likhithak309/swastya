// ============================================================
// SWASTHYA+ APP.JS
// ============================================================

const $ = function(id) {
    return document.getElementById(id);
};


// ============================================================
// AI ERROR HANDLER
// ============================================================

// ============================================================
// AI ERROR HANDLER
// ============================================================

function showAIError(element, error) {

    if (!element) {
        return;
    }

    var message = "";

    if (error && error.message) {
        message = String(error.message).toLowerCase();
    }

    if (
        message.indexOf("usage limit") !== -1 ||
        message.indexOf("quota") !== -1 ||
        message.indexOf("resource_exhausted") !== -1 ||
        message.indexOf("429") !== -1 ||
        message.indexOf("groq") !== -1
    ) {

        element.textContent =
            "✨ Swasthya AI is temporarily unavailable because the AI usage limit has been reached. " +
            "Please try again later.";

    } else {

        element.textContent =
            "Swasthya AI is temporarily unavailable. " +
            "Please try again.";
    }
}

// ============================================================
// GLOBAL VARIABLES
// ============================================================

var chart = null;
var breathing = false;
var breathTimer = null;


// ============================================================
// SIX FEATURES
// ============================================================

var FEATURES = [
    [
        "🥗",
        "Personalized Diet Planning & Nutrition AI",
        "AI creates a nutrition plan using your age, height, weight, activity and goal.",
        "diet"
    ],
    [
        "🤖",
        "AI Health Assistant",
        "Ask about symptoms, sleep, stress, hydration and general wellness.",
        "health"
    ],
    [
        "📊",
        "Smart Analytics Dashboard",
        "Track calories, protein, water, steps and weight with personalized AI insights.",
        "dashboard"
    ],
    [
        "🌸",
        "Women's Wellness",
        "Track cycle information and receive personalized AI wellness guidance.",
        "women"
    ],
    [
        "💊",
        "Family & Medicine Reminder",
        "Add family members and organize prescribed medicine schedules.",
        "family"
    ],
    [
        "🧘",
        "Breathing & Exercise",
        "Guided breathing, exercise ideas and personalized AI routines.",
        "breathing"
    ]
];


// ============================================================
// API HELPER
// ============================================================

async function api(url, options) {

    options = options || {};

    var headers = {};

    if (options.headers) {
        headers = options.headers;
    }

    headers["Content-Type"] = "application/json";

    var response = await fetch(
        url, {
            ...options,
            headers: headers
        }
    );

    var data;

    try {
        data = await response.json();
    } catch (error) {
        data = {
            ok: false,
            message: "Invalid server response."
        };
    }

    if (!response.ok || data.ok === false) {
        throw new Error(
            data.message ||
            "Something went wrong."
        );
    }

    return data;
}


// ============================================================
// NORMAL MESSAGE
// ============================================================

function msg(id, text, error) {

    var element = $(id);

    if (!element) {
        return;
    }

    element.textContent = text;

    if (error) {
        element.style.color = "#c34d5d";
    } else {
        element.style.color = "#23866f";
    }
}


// ============================================================
// NAVIGATION
// ============================================================

function show(page) {

    var logged =
        localStorage.getItem("logged") === "1";

    if (
        logged &&
        (page === "login" || page === "register")
    ) {
        page = "dashboard";
    }

    document
        .querySelectorAll(".page")
        .forEach(function(item) {
            item.classList.remove("active");
        });

    var element = $(page);

    if (!element) {
        console.error("Page not found:", page);
        return;
    }

    element.classList.add("active");

    window.scrollTo({
        top: 0,
        behavior: "smooth"
    });

    if (page === "dashboard") {
        loadDashboard();
    }

    if (page === "profile") {
        loadProfilePage();
    }

    if (page === "diet") {
        loadProfileForDiet();
    }

    if (page === "women") {
        loadWomen();
    }

    if (page === "family") {
        loadFamily();
        loadMedicines();
    }

    updateNav();
}


// ============================================================
// NAVIGATION BAR
// ============================================================

function updateNav() {

    var nav = $("nav");

    if (!nav) {
        return;
    }

    var logged =
        localStorage.getItem("logged") === "1";

    if (logged) {

        nav.innerHTML = `
            <button onclick="show('dashboard')">
                Dashboard
            </button>

            <button onclick="show('diet')">
                Diet AI
            </button>

            <button onclick="show('health')">
                AI Health
            </button>

            <button onclick="show('women')">
                Women's Wellness
            </button>

            <button onclick="show('family')">
                Family & Medicines
            </button>

            <button onclick="show('breathing')">
                Exercise
            </button>

            <button onclick="show('profile')">
                👤 Profile
            </button>

            <button onclick="logout()">
                Logout
            </button>
        `;

    } else {

        nav.innerHTML = `
            <button onclick="show('login')">
                Sign in
            </button>

            <button
                class="primary"
                onclick="show('register')">
                Register
            </button>
        `;
    }
}


// ============================================================
// LOGOUT
// ============================================================

async function logout() {

    try {

        await api(
            "/api/logout", {
                method: "POST"
            }
        );

    } catch (error) {

        console.error(
            "Logout error:",
            error
        );
    }

    localStorage.removeItem("logged");

    updateNav();

    show("home");
}


// ============================================================
// FEATURE CARDS
// ============================================================

function renderFeatures() {

    var grid = $("feature-grid");

    if (!grid) {
        return;
    }

    grid.innerHTML = FEATURES
        .map(function(feature) {

            var icon = feature[0];
            var title = feature[1];
            var description = feature[2];
            var key = feature[3];

            return `
                <article
                    class="card feature"
                    onclick="openFeature('${key}')">

                    <div class="icon">
                        ${icon}
                    </div>

                    <h3>
                        ${title}
                    </h3>

                    <p>
                        ${description}
                    </p>

                    <button>
                        Open →
                    </button>

                </article>
            `;
        })
        .join("");
}


// ============================================================
// OPEN FEATURE
// ============================================================

function openFeature(key) {

    if (
        localStorage.getItem("logged") !== "1"
    ) {

        show("login");

        msg(
            "login-msg",
            "Please sign in to use the wellness features."
        );

        return;
    }

    show(key);
}


// ============================================================
// LOGIN
// ============================================================

var loginForm = $("login-form");

if (loginForm) {

    loginForm.addEventListener(
        "submit",
        async function(event) {

            event.preventDefault();

            try {

                var data = await api(
                    "/api/login", {
                        method: "POST",
                        body: JSON.stringify({
                            email: $("login-email").value.trim(),

                            password: $("login-password").value
                        })
                    }
                );

                localStorage.setItem(
                    "logged",
                    "1"
                );

                msg(
                    "login-msg",
                    data.message
                );

                show("dashboard");

            } catch (error) {

                msg(
                    "login-msg",
                    error.message,
                    true
                );
            }
        }
    );
}


// ============================================================
// REGISTER
// ============================================================

var registerForm = $("register-form");

if (registerForm) {

    registerForm.addEventListener(
        "submit",
        async function(event) {

            event.preventDefault();

            try {

                var data = await api(
                    "/api/register", {
                        method: "POST",
                        body: JSON.stringify({
                            name: $("reg-name").value.trim(),

                            email: $("reg-email").value.trim(),

                            password: $("reg-password").value
                        })
                    }
                );

                localStorage.setItem(
                    "logged",
                    "1"
                );

                msg(
                    "register-msg",
                    data.message
                );

                show("dashboard");

            } catch (error) {

                msg(
                    "register-msg",
                    error.message,
                    true
                );
            }
        }
    );
}


// ============================================================
// PROFILE PAGE
// ============================================================

async function loadProfilePage() {

    try {

        var data =
            await api("/api/profile");

        var profile =
            data.profile || {};

        var user =
            data.user || {};

        if ($("profile-name")) {
            $("profile-name").value =
                user.name || "";
        }

        if ($("profile-birthday")) {
            $("profile-birthday").value =
                profile.birthday || "";
        }

        if ($("profile-age")) {
            $("profile-age").value =
                profile.age || 20;
        }

        if ($("profile-gender")) {
            $("profile-gender").value =
                profile.gender ||
                "Prefer not to say";
        }

        if ($("profile-height")) {
            $("profile-height").value =
                profile.height || 165;
        }

        if ($("profile-weight")) {
            $("profile-weight").value =
                profile.weight || 60;
        }

        if ($("profile-goal")) {
            $("profile-goal").value =
                profile.goal ||
                "Maintain weight";
        }

        if ($("profile-activity")) {
            $("profile-activity").value =
                profile.activity ||
                "Moderately active";
        }

        if ($("profile-water")) {
            $("profile-water").value =
                profile.water_goal ||
                2500;
        }

        var preview =
            $("profile-preview");

        var placeholder =
            $("profile-photo-placeholder");

        if (
            profile.profile_picture &&
            preview
        ) {

            preview.src =
                profile.profile_picture +
                "?t=" +
                Date.now();

            preview.style.display = "block";

            if (placeholder) {
                placeholder.style.display = "none";
            }

        } else {

            if (preview) {
                preview.style.display = "none";
            }

            if (placeholder) {
                placeholder.style.display = "grid";
            }
        }

    } catch (error) {

        msg(
            "profile-msg",
            error.message,
            true
        );
    }
}


// ============================================================
// PROFILE SAVE
// ============================================================

var profileForm =
    $("profile-form");

if (profileForm) {

    profileForm.addEventListener(
        "submit",
        async function(event) {

            event.preventDefault();

            try {

                var data =
                    await api(
                        "/api/profile", {
                            method: "POST",

                            body: JSON.stringify({

                                name: $("profile-name")
                                    .value
                                    .trim(),

                                birthday: $("profile-birthday")
                                    .value,

                                age: $("profile-age")
                                    .value,

                                gender: $("profile-gender")
                                    .value,

                                height: $("profile-height")
                                    .value,

                                weight: $("profile-weight")
                                    .value,

                                goal: $("profile-goal")
                                    .value,

                                activity: $("profile-activity")
                                    .value,

                                water_goal: $("profile-water")
                                    .value
                            })
                        }
                    );

                msg(
                    "profile-msg",
                    data.message
                );

                updateNav();

            } catch (error) {

                msg(
                    "profile-msg",
                    error.message,
                    true
                );
            }
        }
    );
}


// ============================================================
// PROFILE PICTURE
// ============================================================

var profilePicture =
    $("profile-picture");

if (profilePicture) {

    profilePicture.addEventListener(
        "change",
        async function() {

            var file =
                profilePicture.files[0];

            if (!file) {
                return;
            }

            var allowedTypes = [
                "image/png",
                "image/jpeg",
                "image/webp"
            ];

            if (
                allowedTypes.indexOf(file.type) === -1
            ) {

                msg(
                    "profile-photo-msg",
                    "Please select a PNG, JPG or WEBP image.",
                    true
                );

                profilePicture.value = "";

                return;
            }

            var maxSize =
                5 * 1024 * 1024;

            if (file.size > maxSize) {

                msg(
                    "profile-photo-msg",
                    "Image must be smaller than 5 MB.",
                    true
                );

                profilePicture.value = "";

                return;
            }

            var formData =
                new FormData();

            formData.append(
                "profile_picture",
                file
            );

            if ($("profile-photo-msg")) {
                $("profile-photo-msg")
                    .textContent =
                    "Uploading...";
            }

            try {

                var response =
                    await fetch(
                        "/api/profile/picture", {
                            method: "POST",
                            body: formData
                        }
                    );

                var data;

                try {
                    data = await response.json();
                } catch (jsonError) {
                    data = {
                        ok: false,
                        message: "Invalid server response."
                    };
                }

                if (!response.ok ||
                    !data.ok
                ) {

                    throw new Error(
                        data.message ||
                        "Upload failed."
                    );
                }

                if ($("profile-preview")) {

                    $("profile-preview").src =
                        data.profile_picture +
                        "?t=" +
                        Date.now();

                    $("profile-preview")
                        .style.display =
                        "block";
                }

                if ($("profile-photo-placeholder")) {

                    $("profile-photo-placeholder")
                        .style.display =
                        "none";
                }

                if ($("profile-photo-msg")) {

                    $("profile-photo-msg")
                        .textContent =
                        "Profile picture updated.";

                    $("profile-photo-msg")
                        .style.color =
                        "#23866f";
                }

            } catch (error) {

                if ($("profile-photo-msg")) {

                    $("profile-photo-msg")
                        .textContent =
                        error.message;

                    $("profile-photo-msg")
                        .style.color =
                        "#c34d5d";
                }
            }
        }
    );
}


// ============================================================
// DASHBOARD
// ============================================================

async function loadDashboard() {

    try {

        var data =
            await api("/api/dashboard");

        var profile =
            data.profile || {};

        var target =
            data.targets || {};

        var latest =
            data.latest || {};

        var userName = "there";

        if (
            data.user &&
            data.user.name
        ) {
            userName =
                data.user.name.split(" ")[0];
        }

        if ($("welcome")) {

            $("welcome").textContent =
                "Welcome back, " +
                userName +
                " 👋";
        }

        if (
            $("score") &&
            typeof target.bmi === "number"
        ) {

            var score =
                Math.max(
                    0,
                    Math.min(
                        100,
                        Math.round(
                            100 -
                            Math.abs(
                                target.bmi - 22
                            ) * 3
                        )
                    )
                );

            $("score").textContent =
                score + "/100";
        }

        if ($("calories")) {

            $("calories").textContent =
                latest.calories || 0;
        }

        if ($("protein")) {

            $("protein").textContent =
                (latest.protein || 0) + "g";
        }

        if ($("water")) {

            $("water").textContent =
                (
                    (latest.water || 0) / 1000
                ).toFixed(2) + "L";
        }

        if ($("calorie-target")) {

            $("calorie-target")
                .textContent =
                "target " +
                (target.calories || 0) +
                " kcal";
        }

        if ($("protein-target")) {

            $("protein-target")
                .textContent =
                "target " +
                (target.protein || 0) +
                "g";
        }

        if ($("water-target")) {

            $("water-target")
                .textContent =
                "target " +
                (
                    (profile.water_goal || 2500) /
                    1000
                ).toFixed(1) +
                "L";
        }

        if ($("log-calories")) {

            $("log-calories").value =
                latest.calories ||
                target.calories ||
                0;
        }

        if ($("log-protein")) {

            $("log-protein").value =
                latest.protein ||
                target.protein ||
                0;
        }

        if ($("log-water")) {

            $("log-water").value =
                latest.water ||
                profile.water_goal ||
                2500;
        }

        if ($("log-steps")) {

            $("log-steps").value =
                latest.steps ||
                7000;
        }

        if ($("log-weight")) {

            $("log-weight").value =
                latest.weight ||
                profile.weight ||
                60;
        }

        drawChart(
            data.history || []
        );

        loadAnalyticsAI();

    } catch (error) {

        if (
            error.message &&
            error.message
            .toLowerCase()
            .indexOf("sign in") !== -1
        ) {

            localStorage.removeItem(
                "logged"
            );

            show("login");
        }
    }
}


// ============================================================
// CHART
// ============================================================

function drawChart(history) {

    var canvas =
        $("chart");

    if (!canvas) {
        return;
    }

    if (
        typeof Chart === "undefined"
    ) {

        console.error(
            "Chart.js is not loaded."
        );

        return;
    }

    if (chart) {

        chart.destroy();
        chart = null;
    }

    var ordered =
        history.slice().reverse();

    chart = new Chart(
        canvas, {
            type: "line",

            data: {

                labels: ordered.map(function(item) {
                    return item.log_date || "";
                }),

                datasets: [

                    {
                        label: "Calories",

                        data: ordered.map(
                            function(item) {
                                return Number(
                                    item.calories || 0
                                );
                            }
                        ),

                        tension: 0.35,

                        fill: true
                    }

                ]
            },

            options: {

                responsive: true,

                maintainAspectRatio: true,

                plugins: {

                    legend: {
                        display: false
                    }
                }
            }
        }
    );
}


// ============================================================
// SAVE PROGRESS
// ============================================================

var progressForm =
    $("progress-form");

if (progressForm) {

    progressForm.addEventListener(
        "submit",
        async function(event) {

            event.preventDefault();

            try {

                var data =
                    await api(
                        "/api/progress", {
                            method: "POST",

                            body: JSON.stringify({

                                calories: $("log-calories")
                                    .value,

                                protein: $("log-protein")
                                    .value,

                                water: $("log-water")
                                    .value,

                                steps: $("log-steps")
                                    .value,

                                weight: $("log-weight")
                                    .value
                            })
                        }
                    );

                msg(
                    "progress-msg",
                    data.message
                );

                await loadDashboard();

            } catch (error) {

                msg(
                    "progress-msg",
                    error.message,
                    true
                );
            }
        }
    );
}


// ============================================================
// ANALYTICS AI
// ============================================================

async function loadAnalyticsAI() {

    var result =
        $("dashboard-insight");

    if (!result) {
        return;
    }

    result.textContent =
        "✦ AI is analyzing your recent wellness progress...";

    try {

        var data =
            await api(
                "/api/analytics-ai", {
                    method: "POST"
                }
            );

        result.textContent =
            data.insight ||
            "No analytics insight received.";

    } catch (error) {

        showAIError(
            result,
            error
        );
    }
}


// ============================================================
// LOAD DIET PROFILE
// ============================================================

async function loadProfileForDiet() {

    try {

        var data =
            await api("/api/profile");

        var profile =
            data.profile || {};

        if ($("diet-age")) {

            $("diet-age").value =
                profile.age || 20;
        }

        if ($("diet-weight")) {

            $("diet-weight").value =
                profile.weight || 60;
        }

        if ($("diet-height")) {

            $("diet-height").value =
                profile.height || 165;
        }

        if ($("diet-goal")) {

            $("diet-goal").value =
                profile.goal ||
                "Maintain weight";
        }

        if ($("diet-gender")) {

            $("diet-gender").value =
                profile.gender ||
                "Prefer not to say";
        }

        if ($("diet-activity")) {

            $("diet-activity").value =
                profile.activity ||
                "Moderately active";
        }

    } catch (error) {

        console.error(
            "Diet profile loading error:",
            error
        );
    }
}


// ============================================================
// DIET AI
// ============================================================

var dietButton =
    $("diet-btn");

if (dietButton) {

    dietButton.addEventListener(
        "click",
        async function() {

            var result =
                $("diet-result");

            if (!result) {
                return;
            }

            result.textContent =
                "✦ Swasthya AI is creating a NEW personalized nutrition plan...";

            try {

                var genderValue =
                    "Prefer not to say";

                var activityValue =
                    "Moderately active";

                if ($("diet-gender")) {
                    genderValue =
                        $("diet-gender").value;
                }

                if ($("diet-activity")) {
                    activityValue =
                        $("diet-activity").value;
                }

                var data =
                    await api(
                        "/api/nutrition", {
                            method: "POST",

                            body: JSON.stringify({

                                age: $("diet-age")
                                    .value,

                                gender: genderValue,

                                weight: $("diet-weight")
                                    .value,

                                height: $("diet-height")
                                    .value,

                                goal: $("diet-goal")
                                    .value,

                                activity: activityValue
                            })
                        }
                    );

                result.textContent =
                    "Estimated calories: " +
                    data.analysis.calories +
                    " kcal/day\n\n" +

                    "Estimated protein: " +
                    data.analysis.protein +
                    " g/day\n\n" +

                    "BMI: " +
                    data.analysis.bmi +
                    "\n\n" +

                    data.analysis.plan;

            } catch (error) {

                showAIError(
                    result,
                    error
                );
            }
        }
    );
}


// ============================================================
// AI HEALTH
// ============================================================

var healthButton =
    $("health-btn");

if (healthButton) {

    healthButton.addEventListener(
        "click",
        async function() {

            var questionElement =
                $("health-question");

            var question = "";

            if (questionElement) {
                question =
                    questionElement.value.trim();
            }

            var result =
                $("health-result");

            if (!result) {
                return;
            }

            if (!question) {

                result.textContent =
                    "Please enter your question.";

                return;
            }

            result.textContent =
                "✦ Swasthya AI is analyzing your specific question...";

            try {

                var data =
                    await api(
                        "/api/ai", {
                            method: "POST",

                            body: JSON.stringify({
                                question: question
                            })
                        }
                    );

                result.textContent =
                    data.response ||
                    data.answer ||
                    "No response received.";

            } catch (error) {

                showAIError(
                    result,
                    error
                );
            }
        }
    );
}


// ============================================================
// WOMEN'S HEALTH SAVE
// ============================================================

var womenForm =
    $("women-form");

if (womenForm) {

    womenForm.addEventListener(
        "submit",
        async function(event) {

            event.preventDefault();

            try {

                var data =
                    await api(
                        "/api/women", {
                            method: "POST",

                            body: JSON.stringify({

                                cycle_length: $("cycle").value,

                                last_period: $("last-period").value,

                                symptoms: $("women-symptoms")
                                    .value,

                                notes: $("women-notes")
                                    .value
                            })
                        }
                    );

                msg(
                    "women-msg",
                    data.message
                );

            } catch (error) {

                msg(
                    "women-msg",
                    error.message,
                    true
                );
            }
        }
    );
}


// ============================================================
// LOAD WOMEN'S HEALTH
// ============================================================

async function loadWomen() {

    try {

        var data =
            await api("/api/women");

        var item =
            data.data || {};

        if ($("cycle")) {

            $("cycle").value =
                item.cycle_length || 28;
        }

        if ($("last-period")) {

            $("last-period").value =
                item.last_period || "";
        }

        if ($("women-symptoms")) {

            $("women-symptoms").value =
                item.symptoms || "";
        }

        if ($("women-notes")) {

            $("women-notes").value =
                item.notes || "";
        }

    } catch (error) {

        msg(
            "women-msg",
            error.message,
            true
        );
    }
}


// ============================================================
// WOMEN'S AI
// ============================================================

var womenAI =
    $("women-ai");

if (womenAI) {

    womenAI.addEventListener(
        "click",
        async function() {

            var result =
                $("women-result");

            if (!result) {
                return;
            }

            result.textContent =
                "✦ Swasthya AI is analyzing your actual cycle information...";

            try {

                var data =
                    await api(
                        "/api/women-ai", {
                            method: "POST",

                            body: JSON.stringify({

                                cycle_length: $("cycle").value,

                                last_period: $("last-period")
                                    .value,

                                symptoms: $("women-symptoms")
                                    .value,

                                notes: $("women-notes")
                                    .value
                            })
                        }
                    );

                result.textContent =
                    data.recommendations ||
                    data.response ||
                    "No AI recommendations received.";

            } catch (error) {

                showAIError(
                    result,
                    error
                );
            }
        }
    );
}


// ============================================================
// FAMILY
// ============================================================

async function loadFamily() {

    try {

        var data =
            await api("/api/family");

        var list =
            $("family-list");

        if (list) {

            if (
                data.members &&
                data.members.length > 0
            ) {

                list.innerHTML =
                    data.members
                    .map(function(member) {

                        return `
                                <div class="item">

                                    <b>
                                        ${escapeHtml(
                                            member.name
                                        )}
                                    </b>

                                    •
                                    ${escapeHtml(
                                        member.relation
                                    )}

                                    ${
                                        member.age
                                            ? " • " +
                                              member.age +
                                              " yrs"
                                            : ""
                                    }

                                </div>
                            `;
                    })
                    .join("");

            } else {

                list.innerHTML = `
                    <p class="muted">
                        No family members yet.
                    </p>
                `;
            }
        }

        var medicineMember =
            $("medicine-member");

        if (medicineMember) {

            if (
                data.members &&
                data.members.length > 0
            ) {

                medicineMember.innerHTML =
                    data.members
                    .map(function(member) {

                        return `
                                <option value="${member.id}">
                                    ${escapeHtml(
                                        member.name
                                    )}
                                    —
                                    ${escapeHtml(
                                        member.relation
                                    )}
                                </option>
                            `;
                    })
                    .join("");

            } else {

                medicineMember.innerHTML = `
                    <option value="">
                        Add a family member first
                    </option>
                `;
            }
        }

    } catch (error) {

        console.error(
            "Family loading error:",
            error
        );
    }
}


// ============================================================
// ESCAPE HTML
// ============================================================

function escapeHtml(value) {

    return String(value || "")
        .replace(
            /[&<>"']/g,
            function(character) {

                var entities = {
                    "&": "&amp;",
                    "<": "&lt;",
                    ">": "&gt;",
                    '"': "&quot;",
                    "'": "&#039;"
                };

                return entities[character];
            }
        );
}


// ============================================================
// ADD FAMILY MEMBER
// ============================================================

var familyForm =
    $("family-form");

if (familyForm) {

    familyForm.addEventListener(
        "submit",
        async function(event) {

            event.preventDefault();

            try {

                var data =
                    await api(
                        "/api/family", {
                            method: "POST",

                            body: JSON.stringify({

                                name: $("fam-name")
                                    .value
                                    .trim(),

                                relation: $("fam-relation")
                                    .value
                                    .trim(),

                                age: $("fam-age")
                                    .value
                            })
                        }
                    );

                familyForm.reset();

                await loadFamily();

                msg(
                    "family-msg",
                    data.message
                );

            } catch (error) {

                msg(
                    "family-msg",
                    error.message,
                    true
                );
            }
        }
    );
}


// ============================================================
// LOAD MEDICINES
// ============================================================

async function loadMedicines() {

    try {

        var data =
            await api("/api/medicines");

        var list =
            $("medicine-list");

        if (!list) {
            return;
        }

        if (
            data.medicines &&
            data.medicines.length > 0
        ) {

            list.innerHTML =
                data.medicines
                .map(function(medicine) {

                    var instructions = "";

                    if (
                        medicine.instructions
                    ) {

                        instructions =
                            " • " +
                            escapeHtml(
                                medicine.instructions
                            );
                    }

                    return `
                            <div class="item">

                                <b>
                                    💊
                                    ${escapeHtml(
                                        medicine.medicine_name
                                    )}
                                </b>

                                —
                                ${escapeHtml(
                                    medicine.member_name
                                )}

                                <br>

                                <span class="muted">

                                    ${escapeHtml(
                                        medicine.dosage || ""
                                    )}

                                    •
                                    ${escapeHtml(
                                        medicine.medicine_time || ""
                                    )}

                                    ${instructions}

                                </span>

                            </div>
                        `;
                })
                .join("");

        } else {

            list.innerHTML = `
                <p class="muted">
                    No medicine reminders yet.
                </p>
            `;
        }

    } catch (error) {

        console.error(
            "Medicine loading error:",
            error
        );
    }
}


// ============================================================
// ADD MEDICINE
// ============================================================

var medicineForm =
    $("medicine-form");

if (medicineForm) {

    medicineForm.addEventListener(
        "submit",
        async function(event) {

            event.preventDefault();

            try {

                var data =
                    await api(
                        "/api/medicines", {
                            method: "POST",

                            body: JSON.stringify({

                                member_id: $("medicine-member")
                                    .value,

                                medicine_name: $("medicine-name")
                                    .value
                                    .trim(),

                                dosage: $("medicine-dose")
                                    .value
                                    .trim(),

                                medicine_time: $("medicine-time")
                                    .value,

                                instructions: $("medicine-instructions")
                                    .value
                                    .trim()
                            })
                        }
                    );

                medicineForm.reset();

                await loadMedicines();

                alert(
                    data.message
                );

            } catch (error) {

                alert(
                    error.message
                );
            }
        }
    );
}


// ============================================================
// MEDICINE AI
// ============================================================

var medicineAI =
    $("medicine-ai");

if (medicineAI) {

    medicineAI.addEventListener(
        "click",
        async function() {

            var result =
                $("medicine-result");

            if (!result) {
                return;
            }

            result.textContent =
                "✦ Swasthya AI is organizing your medicine reminders...";

            try {

                var question =
                    "";

                if ($("medicine-question")) {

                    question =
                        $("medicine-question")
                        .value
                        .trim();
                }

                var data =
                    await api(
                        "/api/medicine-ai", {
                            method: "POST",

                            body: JSON.stringify({
                                question: question
                            })
                        }
                    );

                result.textContent =
                    data.response ||
                    data.answer ||
                    "No AI response received.";

            } catch (error) {

                showAIError(
                    result,
                    error
                );
            }
        }
    );
}


// ============================================================
// BREATHING EXERCISE
// ============================================================

var breathButton =
    $("breath-btn");

if (breathButton) {

    breathButton.addEventListener(
        "click",
        function() {

            breathing = !breathing;

            if (!breathing) {

                clearInterval(
                    breathTimer
                );

                if ($("breath-circle")) {

                    $("breath-circle")
                        .style.transform =
                        "scale(1)";

                    $("breath-circle")
                        .textContent =
                        "Ready";
                }

                if ($("breath-label")) {

                    $("breath-label")
                        .textContent =
                        "4 seconds inhale • 4 seconds exhale";
                }

                breathButton.textContent =
                    "Start breathing";

                return;
            }

            breathButton.textContent =
                "Stop";

            var inhale = true;

            function tick() {

                if ($("breath-circle")) {

                    $("breath-circle")
                        .textContent =
                        inhale ?
                        "Inhale" :
                        "Exhale";

                    $("breath-circle")
                        .style.transform =
                        inhale ?
                        "scale(1.25)" :
                        "scale(0.85)";
                }

                if ($("breath-label")) {

                    $("breath-label")
                        .textContent =
                        inhale ?
                        "Breathe in slowly for 4 seconds" :
                        "Breathe out slowly for 4 seconds";
                }

                inhale = !inhale;
            }

            tick();

            breathTimer =
                setInterval(
                    tick,
                    4000
                );
        }
    );
}


// ============================================================
// EXERCISE AI
// ============================================================

var exerciseAI =
    $("exercise-ai");

if (exerciseAI) {

    exerciseAI.addEventListener(
        "click",
        async function() {

            var result =
                $("exercise-result");

            if (!result) {
                return;
            }

            result.textContent =
                "✦ Swasthya AI is creating a personalized exercise routine...";

            try {

                var data =
                    await api(
                        "/api/exercises-ai", {
                            method: "POST",

                            body: JSON.stringify({

                                goal: "general wellness, mobility, fitness and stress reduction"
                            })
                        }
                    );

                result.textContent =
                    data.recommendations ||
                    data.response ||
                    "No exercise routine received.";

            } catch (error) {

                showAIError(
                    result,
                    error
                );
            }
        }
    );
}


// ============================================================
// INITIALIZATION
// ============================================================

renderFeatures();

updateNav();


// ============================================================
// CHECK FLASK SESSION
// ============================================================

async function checkSession() {

    try {

        var data =
            await api("/api/me");

        if (data.user) {

            localStorage.setItem(
                "logged",
                "1"
            );

            updateNav();

        } else {

            localStorage.removeItem(
                "logged"
            );

            updateNav();
        }

    } catch (error) {

        localStorage.removeItem(
            "logged"
        );

        updateNav();
    }
}


checkSession();