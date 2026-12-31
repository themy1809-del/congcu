;;; QC_DON_SO.lsp - Don so diem do tren sketch QC. App Sketch QC tu cai; hoac nap bang APPLOAD.
;;; QCXOA    : bam vao nhan, xoa diem do do, cac so sau tu don len
;;; QCDON    : don lai so sau khi da tu xoa bang phim Delete
;;; QCTUDONG : bat/tat tu don so ngay sau moi lan xoa (mac dinh BAT)
;;; A1~A18 la diem co dinh theo quy tac do, KHONG bao gio bi doi so. Nhan A don tu A19, nhan P (plumb) va L (level) don tu 1.
;;; Xoa chu nhan thi o vuong cua nhan tu mat theo.
;;; Moi lan doi so ghi vao file <ten ban ve>_DOI_SO.txt canh ban ve.
(vl-load-com)
(setq *qc-tu* 19)
(if (not *qc-loc*)
  (setq *qc-loc*
    '((-4 . "<OR")
        (-4 . "<AND") (0 . "TEXT") (8 . "QC-NHAN,SKETCH-QC") (1 . "A#*,P#*,L#*") (-4 . "AND>")
        (-4 . "<AND") (0 . "INSERT") (2 . "NHAN_QC*") (66 . 1) (-4 . "AND>")
      (-4 . "OR>"))))

;; moi day nhan mot khoang ma so rieng: (chu ma-goc so-bat-dau-don)
(setq *qc-day* (list (list "A" 0 *qc-tu*) (list "P" 10000 1) (list "L" 20000 1)))
;; "A25" -> 25, "L4" -> 20004, chuoi khac -> nil
(defun qc:so (s / d)
  (if (and s (wcmatch s "A#*,P#*,L#*") (< (strlen s) 5) (not (wcmatch (substr s 2) "*[~0-9]*")))
    (progn (setq d (assoc (substr s 1 1) *qc-day*)) (+ (cadr d) (atoi (substr s 2)))) nil))
;; 20004 -> "L4"
(defun qc:ten (n / d)
  (foreach x *qc-day* (if (>= n (cadr x)) (setq d x)))
  (strcat (car d) (itoa (- n (cadr d)))))
;; diem duoc phep don (khong phai A1~A18)
(defun qc:dondc (n) (>= n *qc-tu*))

(defun qc:tam (d) (if (or (/= 0 (cdr (assoc 72 d))) (/= 0 (cond ((cdr (assoc 73 d))) ((cdr (assoc 74 d))) (T 0)))) (cdr (assoc 11 d)) (cdr (assoc 10 d))))

;; moi nhan trong ban ve: (so ename-chu tam cao ename-goc)
(defun qc:quet ( / ss i e d a n kq)
  (setq ss (ssget "_X" *qc-loc*) i 0)
  (if ss
    (repeat (sslength ss)
      (setq e (ssname ss i) d (entget e) i (1+ i))
      (if (= "TEXT" (cdr (assoc 0 d)))
        (if (setq n (qc:so (cdr (assoc 1 d)))) (setq kq (cons (list n e (qc:tam d) (cdr (assoc 40 d)) e) kq)))
        (progn
          (setq a (entnext e))
          (while (and a (= "ATTRIB" (cdr (assoc 0 (setq d (entget a))))))
            (if (and (= "TEN" (cdr (assoc 2 d))) (setq n (qc:so (cdr (assoc 1 d))))) (setq kq (cons (list n a (qc:tam d) (cdr (assoc 40 d)) e) kq)))
            (setq a (entnext a)))))))
  kq)

(defun qc:ghi (doi / f)
  (if (and (= 1 (getvar "DWGTITLED")) (setq f (open (strcat (getvar "DWGPREFIX") (vl-filename-base (getvar "DWGNAME")) "_DOI_SO.txt") "a")))
    (progn
      (write-line "--- DOI SO DIEM DO (cu -> moi) ---" f)
      (foreach c doi (write-line (strcat (qc:ten (car c)) " -> " (qc:ten (cdr c))) f))
      (close f))))

;; don so tu *qc-tu*, tra ve danh sach (cu . moi) da doi
(defun qc:don ( / ds so k doi c d)
  (setq ds (qc:quet) so nil)
  (foreach q ds (if (and (qc:dondc (car q)) (not (member (car q) so))) (setq so (cons (car q) so))))
  (setq so (vl-sort so '<) doi nil)
  (foreach d *qc-day*
    (setq k (+ (cadr d) (caddr d)))
    (foreach n so
      (if (and (>= n (cadr d)) (< n (+ (cadr d) 10000)))
        (progn (if (/= n k) (setq doi (cons (cons n k) doi))) (setq k (1+ k))))))
  (setq doi (reverse doi))
  (foreach q ds
    (if (setq c (assoc (car q) doi))
      (progn
        (setq d (entget (cadr q)))
        (entmod (subst (cons 1 (qc:ten (cdr c))) (assoc 1 d) d))
        (entupd (nth 4 q)))))
  (if doi
    (progn
      (qc:ghi doi)
      (princ (strcat "\nDa don " (itoa (length doi)) " so: "))
      (foreach c doi (princ (strcat (qc:ten (car c)) "->" (qc:ten (cdr c)) "  "))))
    (princ "\nSo da lien tuc, khong phai don."))
  doi)

;; khung bao cua mot polyline: (xmin ymin xmax ymax)
(defun qc:khung (e / x y)
  (foreach g (entget e) (if (= 10 (car g)) (setq x (cons (cadr g) x) y (cons (caddr g) y))))
  (list (apply 'min x) (apply 'min y) (apply 'max x) (apply 'max y)))

;; xoa o vuong quanh diem p (chu cao h, layer lop), ca o goc do lien ke neu la nhan 2 cot
(defun qc:xoao (p h lop / ss i e b o ds t2 tt)
  (setq ss (ssget "_X" (list '(0 . "LWPOLYLINE") (cons 8 lop))) i 0)
  (if ss
    (repeat (sslength ss)
      (setq e (ssname ss i) i (1+ i) b (qc:khung e))
      (if (and (< (- (caddr b) (car b)) (* 5.5 h)) (< (- (cadddr b) (cadr b)) (* 5.5 h))) (setq ds (cons (cons e b) ds)))))
  (foreach c ds (if (and (<= (cadr c) (car p) (nth 3 c)) (<= (nth 2 c) (cadr p) (nth 4 c)) (< (distance (list (car p) (cadr p)) (list (/ (+ (cadr c) (nth 3 c)) 2.0) (/ (+ (nth 2 c) (nth 4 c)) 2.0))) (* 0.3 h))) (setq o c)))
  (if o
    (progn
      (foreach c ds
        (if (and (not (eq (car c) (car o))) (< (abs (- (nth 2 c) (nth 2 o))) (* 0.05 h)) (< (abs (- (nth 4 c) (nth 4 o))) (* 0.05 h)) (< (abs (- (cadr c) (nth 3 o))) (* 0.05 h)))
          (setq t2 c)))
      (if t2
        (progn
          (setq ss (ssget "_X" (list '(0 . "TEXT") (cons 8 lop))) i 0)
          (if ss
            (repeat (sslength ss)
              (setq e (ssname ss i) i (1+ i) tt (qc:tam (entget e)))
              (if (and (< (cadr t2) (car tt) (nth 3 t2)) (< (nth 2 t2) (cadr tt) (nth 4 t2))) (entdel e))))
          (entdel (car t2))))
      (entdel (car o)))))

;; xoa mot nhan: chu + o vuong
(defun qc:xoa1 (q)
  (if (eq (cadr q) (nth 4 q)) (qc:xoao (caddr q) (cadddr q) (cdr (assoc 8 (entget (cadr q))))))
  (entdel (nth 4 q)))

;; dim co chu nam gan nhan nhat (trong 7 lan cao chu)
(defun qc:dim (q / ss i e d kc gan ra)
  (setq ss (ssget "_X" '((0 . "DIMENSION"))) i 0 gan (* 7.0 (cadddr q)))
  (if ss
    (repeat (sslength ss)
      (setq e (ssname ss i) i (1+ i) d (cdr (assoc 11 (entget e))))
      (if (and d (< (setq kc (distance (list (car d) (cadr d)) (list (car (caddr q)) (cadr (caddr q))))) gan)) (setq gan kc ra e))))
  ra)

(defun qc:hoi (cau / r) (initget "Co Khong") (setq r (getkword (strcat cau " [Co/Khong] <Co>: "))) (/= r "Khong"))

(defun qc:mo () (vla-startundomark (vla-get-activedocument (vlax-get-acad-object))))
(defun qc:dong () (vla-endundomark (vla-get-activedocument (vlax-get-acad-object))))

(defun c:QCXOA ( / *error* p ds q gan kc dm ss i khac n)
  (defun *error* (m) (qc:dong) (if (not (wcmatch (strcase m) "*CANCEL*,*QUIT*,*BREAK*")) (princ (strcat "\nLoi: " m))) (princ))
  (qc:mo)
  (while (setq p (getpoint "\nBam vao nhan can xoa (Enter = xong): "))
    (setq p (trans p 1 0) ds (qc:quet) q nil gan nil)
    (foreach c ds (setq kc (distance (list (car p) (cadr p)) (list (car (caddr c)) (cadr (caddr c))))) (if (and (< kc (* 4.0 (cadddr c))) (or (not gan) (< kc gan))) (setq gan kc q c)))
    (if (not q)
      (princ "\nKhong thay nhan nao o cho vua bam.")
      (progn
        (setq n (car q))
        (princ (strcat "\nXoa " (qc:ten n) "."))
        (if (setq dm (qc:dim q)) (progn (redraw dm 3) (if (qc:hoi "\nXoa luon dim dang sang?") (entdel dm) (redraw dm 4))))
        (setq khac nil)
        (foreach c ds (if (and (= n (car c)) (not (eq (cadr c) (cadr q)))) (setq khac (cons c khac))))
        (qc:xoa1 q)
        (if khac
          (if (qc:hoi (strcat "\n" (qc:ten n) " con o " (itoa (length khac)) " cho khac tren ban ve. Xoa het nhan do?")) (foreach c khac (qc:xoa1 c)) (princ (strcat "\nGiu " (qc:ten n) " o cho khac nen so nay khong bi don."))))
        (princ "\nChon them net can xoa cung (Enter = bo qua): ")
        (if (setq ss (ssget)) (progn (setq i 0) (repeat (sslength ss) (entdel (ssname ss i)) (setq i (1+ i)))))
        (if (< n *qc-tu*) (princ (strcat "\n" (qc:ten n) " la diem co dinh (A1~A18): da xoa nhung KHONG don so.")))
        (qc:don))))
  (qc:dong)
  (princ))

(defun c:QCDON ( / *error*)
  (defun *error* (m) (qc:dong) (princ (strcat "\nLoi: " m)) (princ))
  (qc:mo) (qc:don) (qc:dong) (princ))

;; tu don: chi chay khi lenh ERASE vua lam mat mot so nhan (so trong co san tu truoc khong bi dong den)
(defun qc:cacso ( / so) (foreach q (qc:quet) (if (not (member (car q) so)) (setq so (cons (car q) so)))) so)
(defun qc:truoc (r ds)
  (if (and *qc-tudong* (= "ERASE" (strcase (car ds))))
    (setq *qc-nhan* (mapcar '(lambda (q) (list (car q) (cadr q) (caddr q) (cadddr q) (nth 4 q) (cdr (assoc 8 (entget (nth 4 q)))))) (qc:quet))))
  (princ))
(defun qc:saulenh (r ds / nay mat cu)
  (if (and *qc-tudong* *qc-nhan* (= "ERASE" (strcase (car ds))))
    (progn
      (setq cu *qc-nhan* *qc-nhan* nil nay (qc:cacso) mat nil)
      (foreach q cu
        (if (not (entget (nth 4 q)))
          (progn
            (if (eq (cadr q) (nth 4 q)) (qc:xoao (caddr q) (cadddr q) (nth 5 q)))
            (if (and (qc:dondc (car q)) (not (member (car q) nay))) (setq mat T)))))
      (if mat (qc:don))))
  (princ))
(defun c:QCTUDONG ()
  (setq *qc-tudong* (not *qc-tudong*))
  (princ (if *qc-tudong* "\nTu don so: BAT. Xoa nhan bang Delete la so tu don." "\nTu don so: TAT.")) (princ))

(setq *qc-tudong* T)
(if (not *qc-reactor*) (setq *qc-reactor* (vlr-command-reactor nil '((:vlr-commandwillstart . qc:truoc) (:vlr-commandended . qc:saulenh)))))
(princ "\nQC DON SO 1.2: xoa nhan A, P, L la so tu don (dang BAT). Lenh: QCXOA, QCDON, QCTUDONG (bat/tat).")
(princ)
