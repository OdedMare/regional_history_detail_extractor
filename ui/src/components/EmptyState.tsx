import { Brain, Clock, MapPin } from "lucide-react";

export function EmptyState() {
  return (
    <div className="card empty">
      <h2>מה תראו כאן</h2>
      <ul>
        <li><Clock size={18} /> <span><b>מתי</b>: זמן האירוע, מאיזו מילה בדיווח הוא נקרא, וכמה הוא מדויק.</span></li>
        <li><MapPin size={18} /> <span><b>איפה</b>: כל נ״צ שבדיווח, באיזו רשת הוא כתוב, והמרה לקו רוחב ואורך.</span></li>
        <li><Brain size={18} /> <span><b>תהליך המחשבה</b>: מה המודל הבין, מה הקוד בדק, ומה נזרק ולמה.</span></li>
      </ul>
      <p className="muted">הדביקו דיווח, או שורה שלמה מייצוא וואטסאפ, ולחצו חלץ. שום דבר לא נשמר בטבלה.</p>
    </div>
  );
}
