import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import {
  Modal,
  ModalTrigger,
  ModalContent,
  ModalTitle,
  ModalClose,
} from "@/components/design-system/Modal";

describe("Modal", () => {
  it("trigger opens content; close button closes", async () => {
    render(
      <Modal>
        <ModalTrigger>open</ModalTrigger>
        <ModalContent>
          <ModalTitle>my-modal</ModalTitle>
          <ModalClose>close</ModalClose>
        </ModalContent>
      </Modal>,
    );
    await userEvent.click(screen.getByText("open"));
    expect(await screen.findByText("my-modal")).toBeInTheDocument();
    await userEvent.click(screen.getByText("close"));
    expect(screen.queryByText("my-modal")).not.toBeInTheDocument();
  });
});
