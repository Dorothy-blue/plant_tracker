$(document).ready(function () {

    $(".water-btn").click(function () {

        let button = $(this);
        let plantId = button.data("plant-id");

        $.ajax({
            url: "/api/plant/water",
            method: "POST",
            data: {
                plant_id: plantId
            },
            success: function (response) {

                if (response.success) {
                    $("#next-watering-" + plantId).text(response.next_watering);
                    $("#message-" + plantId).text("Watered successfully.");
                } else {
                    $("#message-" + plantId).text(response.message);
                }
            },
            error: function () {
                $("#message-" + plantId).text("Server error.");
            }
        });

    });


    if ($("#gallery-results").length) {
        loadPublicPlants();
    }

    $("#gallery-search-btn").click(function () {
        loadPublicPlants();
    });

    $("#gallery-type, #gallery-sunlight, #gallery-difficulty").change(function () {
        loadPublicPlants();
    });


    $(".admin-action-btn").click(function () {

        let button = $(this);
        let userId = button.data("user-id");
        let action = button.data("action");

        let confirmMessage = "Are you sure you want to " + action + " this user?";

        if (!window.confirm(confirmMessage)) {
            return;
        }

        $.ajax({
            url: "/api/admin/user/action",
            method: "POST",
            data: {
                user_id: userId,
                action: action
            },
            success: function (response) {

                if (response.success) {

                    $("#admin-message-" + userId).text(response.message);

                    if (action === "enable") {
                        $("#user-status-" + userId).text("active");
                    }

                    if (action === "disable") {
                        $("#user-status-" + userId).text("disabled");
                    }

                    if (action === "delete") {
                        $("#user-row-" + userId).remove();
                    }

                } else {
                    $("#admin-message-" + userId).text(response.message);
                }
            },
            error: function () {
                $("#admin-message-" + userId).text("Server error.");
            }
        });

    });

});


function loadPublicPlants() {

    let search = $("#gallery-search").val();
    let type = $("#gallery-type").val();
    let sunlight = $("#gallery-sunlight").val();
    let difficulty = $("#gallery-difficulty").val();

    $.ajax({
        url: "/api/public-plants",
        method: "GET",
        data: {
            search: search,
            type: type,
            sunlight: sunlight,
            difficulty: difficulty
        },
        success: function (plants) {

            let html = "";

            if (plants.length === 0) {
                html = "<p>No public plants found.</p>";
            }

            for (let i = 0; i < plants.length; i++) {

                let plant = plants[i];

                let photoHtml = "No photo";

                if (plant.photo_path) {
                    photoHtml = '<img src="/static/' + plant.photo_path + '" width="120">';
                }

                html += `
                    <a class="plant-card-link" href="/plant/${plant.id}">
                        <div class="plant-card">
                            ${photoHtml}
                            <h3>${plant.name}</h3>
                            <p><strong>Species:</strong> ${plant.species || ""}</p>
                            <p><strong>Type:</strong> ${plant.type || ""}</p>
                            <p><strong>Sunlight:</strong> ${plant.sunlight || ""}</p>
                            <p><strong>Difficulty:</strong> ${plant.difficulty || ""}</p>
                            <p><strong>Water every:</strong> ${plant.water_frequency || ""} days</p>
                        </div>
                    </a>
                `;
            }

            $("#gallery-results").html(html);
        },
        error: function () {
            $("#gallery-results").html("<p>Could not load plants.</p>");
        }
    });
}