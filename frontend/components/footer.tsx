export function Footer() {
  return (
    <footer className="border-t border-gray-200 bg-white">
      <div className="mx-auto flex max-w-[1600px] flex-col gap-1 px-6 py-6 text-xs text-muted md:flex-row md:items-center md:justify-between">
        <p>
          Data: Central Pollution Control Board (CPCB) via data.gov.in · Government
          Open Data License – India (GODL)
        </p>
        <p>
          India Air Quality Analytics · AQI methodology follows CPCB National AQI
        </p>
      </div>
    </footer>
  );
}
