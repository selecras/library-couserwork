const idUsernameChoices = document.querySelectorAll(
    'input[name="id_or_username"]'
);

const inputLabel = document.getElementById("id_username_label");

function changeChoice() {
    const choice = document.querySelector(
        'input[name="id_or_username"]:checked'
    ).value;

    if (choice === "id") {
        inputLabel.textContent = "Введите ID:";
    } else {
        inputLabel.textContent = "Введите юзернейм:";
    }
}

idUsernameChoices.forEach(function (radio) {
    radio.addEventListener("change", changeChoice);
});

changeChoice();