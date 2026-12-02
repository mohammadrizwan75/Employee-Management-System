
// ==============================
// EMPLOYEE REGISTRATION VALIDATION
// ==============================

document.addEventListener("DOMContentLoaded", function () {

    const registerForm = document.getElementById("registerForm");

    if (registerForm) {

        registerForm.addEventListener("submit", function (event) {

            const password = document.getElementById("password").value;
            const confirmPassword = document.getElementById("confirm_password").value;

            const passwordPattern =
                /^(?=.*[A-Z])(?=.*[a-z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{8,}$/;

            if (!passwordPattern.test(password)) {
                event.preventDefault();

                alert(
                    "Password must contain at least 8 characters, " +
                    "one uppercase letter, one lowercase letter, " +
                    "one number and one special character."
                );

                return;
            }

            if (password !== confirmPassword) {
                event.preventDefault();

                alert("Passwords do not match. Please try again.");

                return;
            }
        });
    }


    // ==============================
    // MOBILE NUMBER VALIDATION
    // ==============================

    const phoneInputs = document.querySelectorAll('input[name="phone"]');

    phoneInputs.forEach(function (phoneInput) {

        phoneInput.addEventListener("input", function () {

            this.value = this.value.replace(/[^0-9]/g, "").slice(0, 10);

        });

    });


    // ==============================
    // ADD EMPLOYEE FORM
    // ==============================

    const addEmployeeButton = document.getElementById("showAddEmployee");

    const addEmployeeForm = document.getElementById("addEmployeeForm");

    if (addEmployeeButton && addEmployeeForm) {

        addEmployeeButton.addEventListener("click", function () {

            addEmployeeForm.classList.toggle("hidden");

        });

    }


    // ==============================
    // DELETE EMPLOYEE CONFIRMATION
    // ==============================

    const deleteForms = document.querySelectorAll(".delete-form");

    deleteForms.forEach(function (form) {

        form.addEventListener("submit", function (event) {

            const confirmDelete = confirm(
                "Are you sure you want to delete this employee?"
            );

            if (!confirmDelete) {
                event.preventDefault();
            }

        });

    });


    // ==============================
    // AUTO HIDE ALERT MESSAGES
    // ==============================

    const alerts = document.querySelectorAll(".alert");

    alerts.forEach(function (alert) {

        setTimeout(function () {

            alert.style.transition = "opacity 0.5s ease";
            alert.style.opacity = "0";

            setTimeout(function () {
                alert.remove();
            }, 500);

        }, 5000);

    });

});
