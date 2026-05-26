import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/design-system/Card";

describe("Card", () => {
  it("renders children", () => {
    render(<Card>hello</Card>);
    expect(screen.getByText("hello")).toBeInTheDocument();
  });

  it("CardHeader / CardTitle / CardBody render children", () => {
    render(
      <Card>
        <CardHeader>
          <CardTitle>title-x</CardTitle>
        </CardHeader>
        <CardBody>body-x</CardBody>
      </Card>,
    );
    expect(screen.getByText("title-x")).toBeInTheDocument();
    expect(screen.getByText("body-x")).toBeInTheDocument();
  });

  it("accepts className", () => {
    const { container } = render(<Card className="custom-class">x</Card>);
    expect(container.firstChild as HTMLElement).toHaveClass("custom-class");
  });
});
