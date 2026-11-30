document.addEventListener("DOMContentLoaded", function () {

    // SEARCH BOOKS

    const searchBook = document.getElementById("searchBook");

    if (searchBook) {

        searchBook.addEventListener("input", function () {

            const searchValue = searchBook.value.toLowerCase();

            const rows = document.querySelectorAll("#bookTable tbody tr");

            rows.forEach(function (row) {

                const text = row.innerText.toLowerCase();

                row.style.display = text.includes(searchValue) ? "" : "none";

            });

        });

    }


    // SEARCH STUDENTS

    const searchStudent = document.getElementById("searchStudent");

    if (searchStudent) {

        searchStudent.addEventListener("input", function () {

            const searchValue = searchStudent.value.toLowerCase();

            const rows = document.querySelectorAll("#studentTable tbody tr");

            rows.forEach(function (row) {

                const text = row.innerText.toLowerCase();

                row.style.display = text.includes(searchValue) ? "" : "none";

            });

        });

    }

});

// AUTO HIDE NOTIFICATIONS

document.addEventListener("DOMContentLoaded", function () {

    const alerts = document.querySelectorAll(".alert");

    alerts.forEach(function (alert) {

        setTimeout(function () {

            alert.style.opacity = "0";
            alert.style.transform = "translateY(-10px)";

            setTimeout(function () {
                alert.remove();
            }, 500);

        }, 4000);

    });

});