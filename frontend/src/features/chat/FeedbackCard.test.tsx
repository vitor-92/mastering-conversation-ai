import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import type { Correction, ErrorCategory } from "../../api/types";
import { CategoriesContext } from "../../lib/categories";
import { FeedbackCard } from "./FeedbackCard";

const category: ErrorCategory = {
  id: "be-vs-have",
  name: "To be x to have",
  description: "",
  lesson: "verb-to-be",
  examples: [],
};

function renderCard(correction: Correction, cardCreated = false) {
  return render(
    <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <CategoriesContext.Provider value={new Map([[category.id, category]])}>
        <FeedbackCard correction={correction} cardCreated={cardCreated} />
      </CategoriesContext.Provider>
    </MemoryRouter>,
  );
}

describe("FeedbackCard", () => {
  it("shows each issue with its explanation, category and lesson link", () => {
    renderCard(
      {
        message_id: "m1",
        is_correct: false,
        corrected_text: "I am 30 years old.",
        issues: [
          {
            category: "be-vs-have",
            original: "I have 30 years",
            corrected: "I am 30 years old",
            explanation: "Idade usa to be.",
          },
        ],
        tip: "Pense em 'estar com'.",
      },
      true,
    );

    expect(screen.getByText("I have 30 years").tagName).toBe("DEL");
    expect(screen.getByText("I am 30 years old").tagName).toBe("INS");
    expect(screen.getByText("Idade usa to be.")).toBeInTheDocument();
    expect(screen.getByText("To be x to have")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ver lição" })).toHaveAttribute(
      "href",
      "/lessons/verb-to-be",
    );
    expect(screen.getByText("Card de revisão criado")).toBeInTheDocument();
  });

  it("praises a correct sentence", () => {
    renderCard({
      message_id: "m1",
      is_correct: true,
      corrected_text: "Hi!",
      issues: [],
      tip: null,
    });
    expect(screen.getByText(/Perfeito/)).toBeInTheDocument();
    expect(screen.queryByRole("list")).not.toBeInTheDocument();
  });
});
