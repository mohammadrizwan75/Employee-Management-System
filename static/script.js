
// =====================================
// EMPLOYEE MANAGEMENT SYSTEM - JAVASCRIPT
// =====================================

document.addEventListener("DOMContentLoaded", function () {

    // =====================================
    // EMPLOYEE REGISTRATION VALIDATION
    // =====================================

    const registerForm = document.getElementById("registerForm");

    if (registerForm) {

        registerForm.addEventListener("submit", function (event) {

            const passwordInput = document.getElementById("password");
            const confirmPasswordInput = document.getElementById("confirm_password");

            if (!passwordInput || !confirmPasswordInput) {
                return;
            }

            const password = passwordInput.value;
            const confirmPassword = confirmPasswordInput.value;

            const passwordPattern =
                /^(?=.*[A-Z])(?=.*[a-z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{8,}$/;

            if (!passwordPattern.test(password)) {

                event.preventDefault();

                alert(
                    "Password must contain at least 8 characters, " +
                    "one uppercase letter, one lowercase letter, " +
                    "one number and one special character."
                );

                passwordInput.focus();
                return;
            }

            if (password !== confirmPassword) {

                event.preventDefault();

                alert("Passwords do not match. Please try again.");

                confirmPasswordInput.focus();
                return;
            }
        });
    }


    // =====================================
    // PASSWORD CONFIRMATION
    // REGISTRATION AND RESET PASSWORD
    // =====================================

    const passwordForms = document.querySelectorAll(
        "#registerForm, #resetPasswordForm"
    );

    passwordForms.forEach(function (form) {

        form.addEventListener("submit", function (event) {

            const passwordInput = form.querySelector(
                'input[name="password"]'
            );

            const confirmInput = form.querySelector(
                'input[name="confirm_password"]'
            );

            if (!passwordInput || !confirmInput) {
                return;
            }

            if (passwordInput.value !== confirmInput.value) {

                event.preventDefault();

                alert("Passwords do not match.");

                confirmInput.focus();
            }
        });
    });


    // =====================================
    // MOBILE NUMBER VALIDATION
    // =====================================

    const phoneInputs = document.querySelectorAll(
        'input[name="phone"]'
    );

    phoneInputs.forEach(function (phoneInput) {

        phoneInput.addEventListener("input", function () {

            this.value = this.value
                .replace(/[^0-9]/g, "")
                .slice(0, 10);

        });

    });


    // =====================================
    // SHOW / HIDE PASSWORD
    // =====================================

    const passwordToggles = document.querySelectorAll(
        "[data-toggle-password]"
    );

    passwordToggles.forEach(function (toggle) {

        toggle.addEventListener("click", function () {

            const targetId = this.getAttribute(
                "data-toggle-password"
            );

            const passwordField = document.getElementById(targetId);

            if (!passwordField) {
                return;
            }

            if (passwordField.type === "password") {

                passwordField.type = "text";
                this.textContent = "Hide";

            } else {

                passwordField.type = "password";
                this.textContent = "Show";

            }

        });

    });


    // =====================================
    // ADD EMPLOYEE FORM TOGGLE
    // =====================================

    const addEmployeeButton = document.getElementById(
        "showAddEmployee"
    );

    const addEmployeeForm = document.getElementById(
        "addEmployeeForm"
    );

    if (addEmployeeButton && addEmployeeForm) {

        addEmployeeButton.addEventListener("click", function () {

            addEmployeeForm.classList.toggle("hidden");

            const isVisible = !addEmployeeForm.classList.contains(
                "hidden"
            );

            addEmployeeButton.textContent = isVisible
                ? "Close Form"
                : "Add Employee";

        });

    }


    // =====================================
    // DELETE EMPLOYEE CONFIRMATION
    // =====================================

    const deleteForms = document.querySelectorAll(
        ".delete-form"
    );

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


    // =====================================
    // AUTO HIDE ALERT MESSAGES
    // =====================================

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


    // =====================================
    // PREVENT DOUBLE FORM SUBMISSION
    // =====================================

    const protectedForms = document.querySelectorAll(
        "#registerForm, #addEmployeeForm, .employee-form"
    );

    protectedForms.forEach(function (form) {

        form.addEventListener("submit", function () {

            const submitButton = form.querySelector(
                'button[type="submit"], input[type="submit"]'
            );

            if (submitButton) {

                submitButton.disabled = true;

                if (submitButton.tagName === "BUTTON") {
                    submitButton.textContent = "Please wait...";
                }

            }

        });

    });

});
