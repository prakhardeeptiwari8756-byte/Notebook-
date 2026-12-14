import { useEffect, useState } from 'react'

// Shows what kind of input the browser sees: pen, mouse or touch, and the pen pressure.
// Handy for checking a pen tablet: if your pen shows up as "mouse", the tablet driver
// is not sending pen data (on Windows, turn on "Windows Ink" in the tablet settings).
export default function PenCheck() {
  const [input, setInput] = useState(null)

  useEffect(() => {
    function onPointer(e) {
      if (e.type === 'pointermove' && e.buttons === 0) return // only while pressing
      setInput({ type: e.pointerType, pressure: e.pressure })
    }
    window.addEventListener('pointerdown', onPointer)
    window.addEventListener('pointermove', onPointer)
    return () => {
      window.removeEventListener('pointerdown', onPointer)
      window.removeEventListener('pointermove', onPointer)
    }
  }, [])

  const isPen = input?.type === 'pen'
  return (
    <div className="tip">
      <b>Pen check</b>
      <br />
      {!input && 'Write on the page with your pen to test it.'}
      {input && (
        <>
          Last input: <b className={isPen ? 'ok' : ''}>{input.type}</b>
          {isPen && <> · pressure {input.pressure.toFixed(2)}</>}
          <br />
          {isPen
            ? 'Your pen works. Lines get thicker when you press harder.'
            : input.type === 'mouse'
              ? 'Using a pen tablet? If this says mouse while you use the pen, turn on Windows Ink in the tablet driver.'
              : 'Touch works too.'}
        </>
      )}
    </div>
  )
}
