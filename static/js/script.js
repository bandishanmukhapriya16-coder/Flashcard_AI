
document.addEventListener("DOMContentLoaded", () => {
    // Sidebar toggle
    const menuToggle = document.getElementById("menuToggle");
    const sidebar = document.getElementById("sidebar");

    if (menuToggle && sidebar) {
        menuToggle.addEventListener("click", () => {
            sidebar.classList.toggle("open");
        });
    }

    // Dark / light theme
    const themeToggle = document.getElementById("themeToggle");

    if (themeToggle) {
        const savedTheme = localStorage.getItem("flashcard-theme");

        if (savedTheme) {
            document.documentElement.setAttribute("data-theme", savedTheme);
        }

        themeToggle.addEventListener("click", () => {
            const currentTheme =
                document.documentElement.getAttribute("data-theme") || "light";

            const newTheme = currentTheme === "dark" ? "light" : "dark";

            document.documentElement.setAttribute("data-theme", newTheme);
            localStorage.setItem("flashcard-theme", newTheme);
        });
    }

    // Flashcard flip interaction
    document.querySelectorAll(".flashcard").forEach((card) => {
        card.addEventListener("click", () => {
            card.classList.toggle("flipped");
        });
    });

    // Confirm delete actions
    document.querySelectorAll("[data-confirm-delete]").forEach((button) => {
        button.addEventListener("click", (event) => {
            const confirmed = window.confirm(
                "Are you sure you want to delete this item?"
            );

            if (!confirmed) {
                event.preventDefault();
            }
        });
    });

    // Close sidebar after selecting a navigation link
    document.querySelectorAll("#sidebar a").forEach((link) => {
        link.addEventListener("click", () => {
            if (sidebar) {
                sidebar.classList.remove("open");
            }
        });
    });

    // Character counter
    document.querySelectorAll("[data-character-counter]").forEach((input) => {
        const counterId = input.dataset.characterCounter;
        const counter = document.getElementById(counterId);

        if (counter) {
            const updateCounter = () => {
                counter.textContent = `${input.value.length} characters`;
            };

            input.addEventListener("input", updateCounter);
            updateCounter();
        }
    });

    console.log("FlashcardGeniusAI JavaScript loaded successfully.");
});
