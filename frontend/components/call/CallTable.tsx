"use client";
import { useReactTable, getCoreRowModel, getSortedRowModel,
         flexRender, type ColumnDef, type SortingState } from "@tanstack/react-table";
import * as React from "react";
import Link from "next/link";
import type { CallResponse } from "@/lib/api";
import { CallStatusBadge } from "./CallStatusBadge";
import { RuntimeBadge } from "./RuntimeBadge";
import { formatDuration, formatPhone } from "@/lib/fmt";

const columns: ColumnDef<CallResponse>[] = [
  {
    header: "Started",
    accessorKey: "started_at",
    cell: (c) => c.getValue<string>() ? new Date(c.getValue<string>()).toLocaleString() : "—",
  },
  { header: "To", accessorKey: "to_number", cell: (c) => formatPhone(c.getValue<string>()) },
  {
    header: "Runtime",
    accessorKey: "runtime_provider",
    cell: (c) => <RuntimeBadge runtime={c.getValue<string>()} />,
  },
  {
    header: "Status",
    accessorKey: "status",
    cell: (c) => <CallStatusBadge status={c.getValue<string>() as never} />,
  },
  {
    header: "Duration",
    accessorKey: "duration_seconds",
    cell: (c) => c.getValue<number | null>() != null ? formatDuration(c.getValue<number>()) : "—",
  },
  {
    id: "actions",
    header: "",
    cell: (c) => <Link className="text-accent hover:underline" href={`/calls/${c.row.original.id}`}>Open</Link>,
  },
];

export function CallTable({ calls }: { calls: CallResponse[] }) {
  const [sorting, setSorting] = React.useState<SortingState>([{ id: "started_at", desc: true }]);
  const table = useReactTable({
    data: calls, columns, state: { sorting }, onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(), getSortedRowModel: getSortedRowModel(),
  });
  return (
    <table className="w-full text-sm">
      <thead className="text-left text-fg-muted">
        {table.getHeaderGroups().map((hg) => (
          <tr key={hg.id}>{hg.headers.map((h) => (
            <th key={h.id} className="py-2 pr-4">{flexRender(h.column.columnDef.header, h.getContext())}</th>
          ))}</tr>
        ))}
      </thead>
      <tbody>
        {table.getRowModel().rows.map((row) => (
          <tr key={row.id} className="border-t border-muted">
            {row.getVisibleCells().map((cell) => (
              <td key={cell.id} className="py-3 pr-4">{flexRender(cell.column.columnDef.cell, cell.getContext())}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
