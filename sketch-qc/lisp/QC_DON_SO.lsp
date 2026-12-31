;;; QC_DON_SO.lsp - Don so diem do tren sketch QC. App Sketch QC tu cai; hoac nap bang APPLOAD.
;;; QCXOA    : bam vao nhan, xoa diem do do, cac so sau tu don len
;;; QCDON    : don lai so sau khi da tu xoa bang phim Delete
;;; QCTUDONG : bat/tat tu don so ngay sau moi lan xoa (mac dinh BAT)
;;; A1~A18 la diem co dinh theo quy tac do, KHONG bao gio bi doi so. Chi don tu A19.
;;; Moi lan doi so ghi vao file <ten ban ve>_DOI_SO.txt canh ban ve.
(vl-load-com)
(setq *qc-tu* 19)
(if (not *qc-loc*)
  (setq *qc-loc*
    '((-4 . "<OR")
        (-4 . "<AND") (0 . "TEXT") (8 . "QC-NHAN,SKETCH-QC") (1 . "A#*") (-4 . "AND>")
        (-4 . "<AND") (0 . "INSERT") (2 . "NHAN_QC*") (66 . 1) (-4 . "AND>")
      (-4 . "OR>"))))

;; "A25" -> 25, chuoi khac -> nil
(defun qc:so (s)
  (if (and s (wcmatch s "A#*") (not (wcmatch (substr s 2) "*[~0-9]*"))) (atoi (substr s 2)) nil))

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
      (foreach c doi (write-line (strcat "A" (itoa (car c)) " -> A" (itoa (cdr c))) f))
      (close f))))

;; don so tu *qc-tu*, tra ve danh sach (cu . moi) da doi
(defun qc:don ( / ds so k doi c d)
  (setq ds (qc:quet) so nil)
  (foreach q ds (if (and (>= (car q) *qc-tu*) (not (member (car q) so))) (setq so (cons (car q) so))))
  (setq so (vl-sort so '<) k *qc-tu* doi nil)
  (foreach n so (if (/= n k) (setq doi (cons (cons n k) doi))) (setq k (1+ k)))
  (setq doi (reverse doi))
  (foreach q ds
    (if (setq c (assoc (car q) doi))
      (progn
        (setq d (entget (cadr q)))
        (entmod (subst (cons 1 (strcat "A" (itoa (cdr c)))) (assoc 1 d) d))
        (entupd (nth 4 q)))))
  (if doi
    (progn
      (qc:ghi doi)
      (princ (strcat "\nDa don " (itoa (length doi)) " so: "))
      (foreach c doi (princ (strcat "A" (itoa (car c)) "->A" (itoa (cdr c)) "  "))))
    (princ "\nSo da lien tuc, khong phai don."))
  doi)

;; khung bao cua mot polyline: (xmin ymin xmax ymax)
(defun qc:khung (e / x y)
  (foreach g (entget e) (if (= 10 (car g)) (setq x (cons (cadr g) x) y (cons (caddr g) y))))
  (list (apply 'min x) (apply 'min y) (apply 'max x) (apply 'max y)))

;; xoa mot nhan: chu + o vuong, ca o goc do lien ke neu la nhan 2 cot
(defun qc:xoa1 (q / h p ss i e b o ds t2 tt)
  (setq p (caddr q) h (cadddr q))
  (if (not (eq (cadr q) (nth 4 q)))
    (entdel (nth 4 q))
    (progn
      (setq ss (ssget "_X" (list '(0 . "LWPOLYLINE") (assoc 8 (entget (cadr q))))) i 0)
      (if ss
        (repeat (sslength ss)
          (setq e (ssname ss i) i (1+ i) b (qc:khung e))
          (if (and (< (- (caddr b) (car b)) (* 5.5 h)) (< (- (cadddr b) (cadr b)) (* 5.5 h))) (setq ds (cons (cons e b) ds)))))
      (foreach c ds (if (and (<= (cadr c) (car p) (nth 3 c)) (<= (nth 2 c) (cadr p) (nth 4 c)) (< (distance p (list (/ (+ (cadr c) (nth 3 c)) 2.0) (/ (+ (nth 2 c) (nth 4 c)) 2.0))) (* 0.3 h))) (setq o c)))
      (if o
        (progn
          (foreach c ds
            (if (and (not (eq (car c) (car o))) (< (abs (- (nth 2 c) (nth 2 o))) (* 0.05 h)) (< (abs (- (nth 4 c) (nth 4 o))) (* 0.05 h)) (< (abs (- (cadr c) (nth 3 o))) (* 0.05 h)))
              (setq t2 c)))
          (if t2
            (progn
              (setq ss (ssget "_X" (list '(0 . "TEXT") (assoc 8 (entget (cadr q))))) i 0)
              (repeat (sslength ss)
                (setq e (ssname ss i) i (1+ i) tt (qc:tam (entget e)))
                (if (and (< (cadr t2) (car tt) (nth 3 t2)) (< (nth 2 t2) (cadr tt) (nth 4 t2))) (entdel e)))
              (entdel (car t2))))
          (entdel (car o))))
      (entdel (cadr q)))))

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
        (princ (strcat "\nXoa A" (itoa n) "."))
        (if (setq dm (qc:dim q)) (progn (redraw dm 3) (if (qc:hoi "\nXoa luon dim dang sang?") (entdel dm) (redraw dm 4))))
        (setq khac nil)
        (foreach c ds (if (and (= n (car c)) (not (eq (cadr c) (cadr q)))) (setq khac (cons c khac))))
        (qc:xoa1 q)
        (if khac
          (if (qc:hoi (strcat "\nA" (itoa n) " con o " (itoa (length khac)) " cho khac tren ban ve. Xoa het nhan do?")) (foreach c khac (qc:xoa1 c)) (princ (strcat "\nGiu A" (itoa n) " o cho khac nen so nay khong bi don."))))
        (princ "\nChon them net can xoa cung (Enter = bo qua): ")
        (if (setq ss (ssget)) (progn (setq i 0) (repeat (sslength ss) (entdel (ssname ss i)) (setq i (1+ i)))))
        (if (< n *qc-tu*) (princ (strcat "\nA" (itoa n) " la diem co dinh (A1~A18): da xoa nhung KHONG don so.")))
        (qc:don))))
  (qc:dong)
  (princ))

(defun c:QCDON ( / *error*)
  (defun *error* (m) (qc:dong) (princ (strcat "\nLoi: " m)) (princ))
  (qc:mo) (qc:don) (qc:dong) (princ))

;; tu don: chi chay khi lenh ERASE vua lam mat mot so nhan (so trong co san tu truoc khong bi dong den)
(defun qc:cacso ( / so) (foreach q (qc:quet) (if (not (member (car q) so)) (setq so (cons (car q) so)))) so)
(defun qc:truoc (r ds) (if (and *qc-tudong* (= "ERASE" (strcase (car ds)))) (setq *qc-truoc* (qc:cacso))) (princ))
(defun qc:saulenh (r ds / nay mat)
  (if (and *qc-tudong* *qc-truoc* (= "ERASE" (strcase (car ds))))
    (progn
      (setq nay (qc:cacso) mat nil)
      (foreach n *qc-truoc* (if (and (>= n *qc-tu*) (not (member n nay))) (setq mat T)))
      (setq *qc-truoc* nil)
      (if mat (qc:don))))
  (princ))
(defun c:QCTUDONG ()
  (setq *qc-tudong* (not *qc-tudong*))
  (princ (if *qc-tudong* "\nTu don so: BAT. Xoa nhan bang Delete la so tu don." "\nTu don so: TAT.")) (princ))

(setq *qc-tudong* T)
(if (not *qc-reactor*) (setq *qc-reactor* (vlr-command-reactor nil '((:vlr-commandwillstart . qc:truoc) (:vlr-commandended . qc:saulenh)))))
(princ "\nQC DON SO: tu don so khi xoa nhan (dang BAT). Lenh: QCXOA, QCDON, QCTUDONG (bat/tat).")
(princ)
