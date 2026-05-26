import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Table, THead, TBody, TR, TH, TD } from "@/components/design-system/Table";

describe("Table", () => {
  it("renders headers and cells", () => {
    render(
      <Table>
        <THead>
          <TR>
            <TH>Name</TH>
            <TH>Age</TH>
          </TR>
        </THead>
        <TBody>
          <TR>
            <TD>Alice</TD>
            <TD>30</TD>
          </TR>
        </TBody>
      </Table>,
    );
    expect(screen.getByText("Name")).toBeInTheDocument();
    expect(screen.getByText("Age")).toBeInTheDocument();
    expect(screen.getByText("Alice")).toBeInTheDocument();
    expect(screen.getByText("30")).toBeInTheDocument();
  });
});
