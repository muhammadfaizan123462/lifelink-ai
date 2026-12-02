export const BLOOD_DISCLAIMER =
  'Compatibility testing is done by the hospital blood bank — this app never decides compatibility.'

export function BloodDisclaimer() {
  return (
    <div className="alert alert-warning mb-4">
      {BLOOD_DISCLAIMER}
    </div>
  )
}
