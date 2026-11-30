export const BLOOD_DISCLAIMER =
  'Compatibility testing is done by the hospital blood bank — this app never decides compatibility.'

export function BloodDisclaimer() {
  return (
    <div className="bg-amber-50 border border-amber-200 text-amber-800 text-sm rounded-lg p-3 mb-4">
      {BLOOD_DISCLAIMER}
    </div>
  )
}
