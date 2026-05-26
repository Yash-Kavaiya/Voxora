import { TriggerCallForm } from "@/components/call/TriggerCallForm";

export default function TriggerPage() {
  return (
    <div className="mx-auto max-w-lg space-y-6">
      <h1 className="text-2xl font-semibold text-fg">Trigger a call</h1>
      <TriggerCallForm />
    </div>
  );
}
