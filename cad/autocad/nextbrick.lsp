;;; ===========================================================================
;;;  nextbrick.lsp · NextBrick «VIT en el lote» dentro de AutoCAD
;;; ===========================================================================
;;;  Cárguelo con APPLOAD (o arrástrelo a la ventana de AutoCAD) y escriba NBAYUDA.
;;;
;;;  Conversa con el puente (cad/autocad/puente.py), que corre el motor en Python,
;;;  con archivos en la carpeta ~/nextbrick-cad/ :
;;;    AutoCAD escribe    req-<id>.json   qué hacer, con el lote y la huella tal como están dibujados
;;;    el puente escribe  res-<id>.lsp    el dibujo ya escrito como listas para entmake
;;;    AutoCAD escribe    hecho-<id>.txt  cuántas entidades dibujó
;;;  La respuesta se lee forma por forma (read) y solo se aplican las funciones nb: de
;;;  una lista blanca, con argumentos que son datos. No se usa load: con SECURELOAD
;;;  activo AutoCAD pediría confirmación por cada archivo de respuesta.
;;;
;;;  AutoLISP puro, sin vla-/ActiveX (no existen en AutoCAD para Mac).
;;;  Cada comando es un solo grupo DESHACER: un Cmd+Z (o el comando U) lo revierte entero.
;;;  Salvo NBDEMO y NBESCUCHA, que dibujan varias veces: U los deshace por partes; y NBMUEVE,
;;;  donde cada paso es un grupo: U vuelve un paso atrás.
;;;
;;;  Señales para el puente (así sabe en qué está AutoCAD, sin adivinar):
;;;    lisp.txt         al cargar: versión, dibujo y, si lo cargó el puente («un clic»), saludo=<id>
;;;    latido-lisp.txt  al empezar cada comando NB*: hora, versión y dibujo
;;;    escucha.txt      cada segundo mientras NBESCUCHA escucha a la app
;;;  La versión sube cada vez que cambian los comandos: el puente compara la cargada con la del archivo.
;;; ===========================================================================

(setq nb:*version* "1.6")
(setq nb:*incluye* "NBMUEVE, NBESCUCHA con Soltar AutoCAD, los modos un clic y dibuja y suelta, NB2DMODE / NB3DMODE, NBAESTHETIC y NBOPTIMAL")
(if (not nb:*espera-s*) (setq nb:*espera-s* 15))          ; espera máxima al puente (s)
(if (not nb:*espera-sin-puente-s*) (setq nb:*espera-sin-puente-s* 4)) ; si el puente no da señales
(if (not nb:*escucha-ms*) (setq nb:*escucha-ms* 200))      ; NBESCUCHA: cada cuánto mira si hay pedido
(if (not nb:*escucha-libre-s*) (setq nb:*escucha-libre-s* 60)) ; NBESCUCHA: sin pedidos por esto, suelta AutoCAD (0: nunca)
(if (not nb:*paso-m*) (setq nb:*paso-m* 1.0))              ; NBMUEVE: cuántos metros mueve cada paso
(setq nb:*un-paso* nil)  ; NBMUEVE: esperar sin DELAY y hacer un solo (command ...) por paso (ver nb:inicio)
(setq nb:*capas* '("NB-LOTE" "NB-ANTEJARDIN" "NB-DISTANCIAMIENTO" "NB-RASANTE"
                   "NB-HUELLA" "NB-FALLA" "NB-COTA" "NB-NOTA" "NB-DETALLE" "NB-DEMO" "NB-MUEVE" "NB-ESCUCHA"))
(setq nb:*permitidas* '(nb:inicio nb:capa nb:tabla nb:estilo-cota nb:e nb:detalle nb:fin nb:error nb:mensaje
                        nb:superponer))
(setq nb:*grupo* "NB_VIVIENDA")       ; grupo con la casa: se mueve entera con un clic
(setq nb:*diccionario* "NEXTBRICK")   ; estado guardado en el dibujo (VIT, lote, régimen)
(setq nb:*dicc-detalle* "NEXTBRICK_DETALLE") ; renglones del detalle (los imprime NBDETALLE)
(vl-catch-all-apply 'vl-load-com nil)  ; Windows antiguo; en el Mac no existe (y lanza un error)

;;; ---------------------------------------------------------------------------
;;;  Carpeta y archivos
;;; ---------------------------------------------------------------------------

(defun nb:casa (/ h)
  (cond ((and (setq h (getenv "HOME")) (/= h "")) h)
        ((and (setq h (getenv "USERPROFILE")) (/= h "")) h)
        (T (vl-string-right-trim "/\\" (getvar "MYDOCUMENTSPREFIX")))))

(defun nb:carpeta (/ d)
  (cond ((and nb:*carpeta* (/= nb:*carpeta* "")) (vl-string-right-trim "/\\" nb:*carpeta*))
        ((and (setq d (getenv "NEXTBRICK_AUTOCAD_DIR")) (/= d "")) (vl-string-right-trim "/\\" d))
        (T (strcat (nb:casa) "/nextbrick-cad"))))

(defun nb:ruta (nombre) (strcat (nb:carpeta) "/" nombre))

(defun nb:asegurar-carpeta (/ d)
  (setq d (nb:carpeta))
  (if (not (vl-file-directory-p d)) (vl-mkdir d))
  (vl-file-directory-p d))

(defun nb:abrir (ruta modo / f)
  ;; UTF-8 explícito (AutoCAD 2021+); si la versión no lo admite, sin codificación.
  (setq f (vl-catch-all-apply 'open (list ruta modo "utf8")))
  (if (or (vl-catch-all-error-p f) (null f)) (setq f (open ruta modo)))
  f)

(defun nb:escribir (ruta texto / tmp f)
  ;; Escribe a un temporal y lo renombra: el puente nunca ve un archivo a medias.
  (setq tmp (strcat ruta ".tmp"))
  (if (findfile tmp) (vl-file-delete tmp))
  (if (setq f (nb:abrir tmp "w"))
    (progn
      (princ texto f)
      (close f)
      (if (findfile ruta) (vl-file-delete ruta))
      (vl-file-rename tmp ruta))))

(defun nb:leer-lineas (ruta / f l out)
  (if (and (findfile ruta) (setq f (nb:abrir ruta "r")))
    (progn
      (while (setq l (read-line f)) (setq out (cons l out)))
      (close f)
      (reverse out))))

(defun nb:borrar (ruta) (if (findfile ruta) (vl-file-delete ruta)))

;;; ---------------------------------------------------------------------------
;;;  Texto y JSON (solo escribir: la respuesta llega como AutoLISP)
;;; ---------------------------------------------------------------------------

(defun nb:unir (lista sep / out)
  (if lista
    (progn (setq out (car lista))
           (foreach x (cdr lista) (setq out (strcat out sep x)))
           out)
    ""))

(defun nb:hex4 (n / s)
  (setq s "")
  (repeat 4
    (setq s (strcat (substr "0123456789abcdef" (1+ (rem n 16)) 1) s)
          n (/ n 16)))
  s)

(defun nb:jtxt (s / out)
  (setq out "")
  (foreach c (vl-string->list (if s s ""))
    (setq out (strcat out
                (cond ((= c 34) "\\\"")
                      ((= c 92) "\\\\")
                      ((< c 32) " ")
                      ((< c 127) (chr c))
                      (T (strcat "\\u" (nb:hex4 c)))))))
  (strcat "\"" out "\""))

(defun nb:num (x / s)
  (setq s (rtos x 2 8))
  (cond ((= (substr s 1 1) ".") (setq s (strcat "0" s)))
        ((= (substr s 1 2) "-.") (setq s (strcat "-0" (substr s 2)))))
  s)

(defun nb:jpar (clave valor) (strcat (nb:jtxt clave) ": " valor))
(defun nb:jnulo (s) (if (and s (/= s "")) (nb:jtxt s) "null"))
(defun nb:jlista (textos) (strcat "[" (nb:unir (mapcar 'nb:jtxt textos) ", ") "]"))
(defun nb:jpts (pts)
  (strcat "[" (nb:unir (mapcar '(lambda (p) (strcat "[" (nb:num (car p)) ", " (nb:num (cadr p)) "]")) pts) ", ") "]"))

(defun nb:hex (h / n c)
  ;; "00F3" → 243; nil si no son 4 dígitos hexadecimales.
  (setq n 0)
  (if (and (= (strlen h) 4)
           (vl-every '(lambda (c) (setq c (vl-position c '(48 49 50 51 52 53 54 55 56 57 65 66 67 68 69 70)))
                                  (if c (setq n (+ (* n 16) c)))) (vl-string->list (strcase h))))
    n))

(defun nb:des-escapar (s / i out cod)
  ;; Los textos del puente llegan en ASCII con escapes \U+00F3; AutoLISP los guarda tal cual y
  ;; AutoCAD los convierte al mostrarlos, pero la línea de comandos falla si un escape queda
  ;; partido entre dos trozos de salida (se ve «cabr\U+00EDa»). Se convierten aquí con chr.
  (setq out "")
  (while (setq i (vl-string-search "\\U+" s))
    (setq cod (nb:hex (substr s (+ i 4) 4))
          out (strcat out (substr s 1 i) (if cod (chr cod) (substr s (1+ i) 7)))
          s   (substr s (+ i 8))))
  (strcat out s))

(defun nb:decir (texto / i)
  ;; Imprime un texto de varias líneas con un princ por línea (AcCoreConsole muestra solo la
  ;; última línea de un princ con varias). Convierte los escapes \U+XXXX (ver nb:des-escapar).
  (setq texto (nb:des-escapar texto))
  (while (setq i (vl-string-search "\n" texto))
    (princ (strcat "\n" (substr texto 1 i)))
    (setq texto (substr texto (+ i 2))))
  (princ (strcat "\n" texto)))

(defun nb:texto (v)
  (cond ((null v) "") ((= (type v) 'STR) v) ((= (type v) 'INT) (itoa v))
        ((= (type v) 'REAL) (rtos v 2 6)) (T (vl-princ-to-string v))))

;;; ---------------------------------------------------------------------------
;;;  Esperas
;;; ---------------------------------------------------------------------------

(defun nb:pausa (ms / t0)
  ;; DELAY deja respirar a AutoCAD; si no está disponible (o en un paso de NBMUEVE, donde cada (command ...)
  ;; cortaría el paso de DESHACER en dos), espera activa acotada.
  (if (or nb:*un-paso* (vl-catch-all-error-p (vl-catch-all-apply '(lambda () (command "_.DELAY" ms)))))
    (progn (setq t0 (getvar "MILLISECS"))
           (while (< 0 (- (+ t0 ms) (getvar "MILLISECS")) (* 2 ms))))))

(defun nb:segundos (cdate / dia hms)
  ;; CDATE (AAAAMMDD.HHMMSS) → segundos desde el comienzo del mes: basta para comparar.
  (setq dia (rem (fix cdate) 100)
        hms (fix (+ (* (- cdate (fix cdate)) 1000000.0) 0.001)))
  (+ (* dia 86400) (* (/ hms 10000) 3600) (* (rem (/ hms 100) 100) 60) (rem hms 100)))

(defun nb:puente-vivo-p (/ l)
  ;; El puente escribe su hora en puente.txt cada segundo.
  (setq l (car (nb:leer-lineas (nb:ruta "puente.txt"))))
  (and l (< (abs (- (nb:segundos (getvar "CDATE")) (nb:segundos (atof l)))) 10)))

(defun nb:nuevo-id ()
  (strcat (vl-string-translate "." "-" (rtos (getvar "CDATE") 2 6)) "-"
          (itoa (rem (abs (getvar "MILLISECS")) 100000))))

;;; ---------------------------------------------------------------------------
;;;  Pedido al puente y respuesta
;;; ---------------------------------------------------------------------------

(defun nb:consultar (accion campos / id req res n i vivo seg paso)
  ;; campos: lista de pares JSON ya escritos con nb:jpar. Devuelve T si llegó la respuesta (si no, deja
  ;; nb:*sin-respuesta* en T). En un paso de NBMUEVE (nb:*un-paso*) espera callado: la línea es del veredicto.
  (if (not (nb:asegurar-carpeta))
    (progn (princ (strcat "\nNextBrick: no puedo crear la carpeta " (nb:carpeta) ".")) nil)
    (progn
      (setq id  (nb:nuevo-id)
            req (nb:ruta (strcat "req-" id ".json"))
            res (nb:ruta (strcat "res-" id ".lsp"))
            vivo (nb:puente-vivo-p))
      (nb:escribir req
        (strcat "{"
          (nb:unir (append (list (nb:jpar "id" (nb:jtxt id))
                                 (nb:jpar "accion" (nb:jtxt accion))
                                 (nb:jpar "version_lisp" (nb:jtxt nb:*version*))
                                 (nb:jpar "dibujo" (nb:jtxt (getvar "DWGNAME"))))
                           campos)
                   ", ")
          "}"))
      (if (not nb:*un-paso*) (princ "\nNextBrick: consultando el motor"))
      (if (and (not vivo) (not nb:*un-paso*)) (princ " (el puente no da señales; espero unos segundos)"))
      (setq seg (if vivo nb:*espera-s* nb:*espera-sin-puente-s*) paso (if nb:*un-paso* 20 100)
            n (* seg (/ 1000 paso)) i 0 nb:*sin-respuesta* nil)
      (while (and (< i n) (not (findfile res)))
        (nb:pausa paso)
        (if (and (= 0 (rem (setq i (1+ i)) 10)) (not nb:*un-paso*)) (princ ".")))
      (if (findfile res)
        (progn (nb:pausa 30)            ; el puente renombra el archivo entero, pero por si acaso
               (nb:ejecutar-respuesta res id)
               (nb:borrar res)
               T)
        (progn
          (nb:borrar req)               ; que el puente no lo atienda tarde
          (setq nb:*sin-respuesta* T)
          (princ "\n")
          (princ (strcat "\nNextBrick: el motor no respondió en " (itoa seg) " s. ¿Está corriendo el puente?"))
          (princ "\n  En la Terminal:  cd <carpeta del repo>/cad && uv run python autocad/puente.py")
          (princ (strcat "\n  Carpeta de intercambio: " (nb:carpeta)))
          nil)))))

(defun nb:literal (x)
  ;; Un argumento de la respuesta, solo si es un dato: texto, número, nil, T, '(...) o (list ...).
  (cond ((or (null x) (eq x T) (numberp x) (= (type x) 'STR)) x)
        ((and (listp x) (eq (car x) 'QUOTE)) (cadr x))
        ((and (listp x) (eq (car x) 'LIST)) (mapcar 'nb:literal (cdr x)))
        (T (setq nb:*literal-malo* T) nil)))

(defun nb:ejecutar-respuesta (ruta id / l forma args r malas)
  (setq nb:*hechas* 0 nb:*fallos* 0 nb:*alternativas* 0 nb:*tipos-fallidos* nil
        nb:*error-motor* nil nb:*vivienda* nil nb:*detalle* nil malas 0)
  (foreach l (nb:leer-lineas ruta)
    (setq l (vl-string-trim " \t\r\n" l))
    (if (and (/= l "") (/= (substr l 1 1) ";"))
      (progn
        (setq forma (vl-catch-all-apply 'read (list l)))
        (setq nb:*literal-malo* nil)
        (if (and (not (vl-catch-all-error-p forma)) (listp forma)
                 (member (car forma) nb:*permitidas*))
          (setq args (mapcar 'nb:literal (cdr forma))))
        (if (or (vl-catch-all-error-p forma) (not (listp forma))
                (not (member (car forma) nb:*permitidas*)) nb:*literal-malo*)
          (setq malas (1+ malas))
          (progn
            (setq r (vl-catch-all-apply (car forma) args))
            (if (vl-catch-all-error-p r)
              (setq malas (1+ malas)
                    nb:*error-lisp* (vl-catch-all-error-message r))))))))
  (if (> malas 0)
    (princ (strcat "\nNextBrick: " (itoa malas) " línea(s) de la respuesta no se pudieron aplicar"
                   (if nb:*error-lisp* (strcat " (" nb:*error-lisp* ")") "") ".")))
  (if (> nb:*fallos* 0)
    (princ (strcat "\nNextBrick: AutoCAD rechazó " (itoa nb:*fallos*) " entidad(es): "
                   (nb:unir (mapcar 'nb:texto nb:*tipos-fallidos*) ", ") ".")))
  (nb:escribir (nb:ruta (strcat "hecho-" id ".txt"))
               (if nb:*error-motor*
                 (strcat "error " nb:*error-motor*)
                 (strcat "ok " (itoa nb:*hechas*) " " (itoa nb:*fallos*) " "
                         (itoa nb:*alternativas*) " " (itoa malas))))
  (null nb:*error-motor*))

;;; ---------------------------------------------------------------------------
;;;  Funciones que llama la respuesta (lista blanca)
;;; ---------------------------------------------------------------------------

(defun nb:inicio (id zona)
  ;; Antes de dibujar: encuadra la zona que ocupará el dibujo y borra lo NB-* anterior (idempotente).
  ;; El zoom va primero porque después no debe haber más (command ...): así AutoCAD deshace el
  ;; comando NextBrick entero con un solo U / Cmd+Z (ver nb:comando).
  ;; Sin zona (un paso de NBMUEVE con la casa a la vista) no se toca el zoom del usuario; igual se hace
  ;; UN (command ...), un DELAY de 1 ms, que cierra el paso anterior: cada paso queda en su grupo DESHACER.
  (cond
    (zona
     (vl-catch-all-apply
       '(lambda () (command "_.ZOOM" "_W" (list (car zona) (cadr zona)) (list (caddr zona) (cadddr zona))))))
    (nb:*un-paso* (vl-catch-all-apply '(lambda () (command "_.DELAY" 1)))))
  (setq nb:*vivienda* nil nb:*detalle* nil)
  (regapp "NEXTBRICK")                  ; la huella del motor trae su marca de orden (XDATA)
  (nb:borrar-anterior)
  T)

(defun nb:superponer (id zona)
  ;; Antes de un dibujo que va encima de la lámina (las miniaturas de NBDEMO): encuadra la zona y borra
  ;; solo lo de la capa NB-DEMO. La lámina, su casa y su estado quedan como estaban.
  (if zona
    (vl-catch-all-apply
      '(lambda () (command "_.ZOOM" "_W" (list (car zona) (cadr zona)) (list (caddr zona) (cadddr zona))))))
  (setq nb:*vivienda* nil nb:*detalle* nil)
  (nb:demo-borrar)
  T)

(defun nb:capa (nombre color grosor descripcion / e d f)
  ;; Crea la capa con el color y grosor del motor (color negativo = apagada, como NB-DETALLE); si
  ;; existe, la desbloquea y descongela (para poder borrar y dibujar) y respeta su color y si está
  ;; encendida o apagada.
  (if (setq e (tblobjname "LAYER" nombre))
    (progn
      (setq d (entget e) f (cdr (assoc 70 d)))
      (if (/= 0 (logand f 5))
        (entmod (subst (cons 70 (logand f (~ 5))) (assoc 70 d) d))))
    (progn
      (regapp "AcAecLayerStandard")
      (entmake (list '(0 . "LAYER") '(100 . "AcDbSymbolTableRecord") '(100 . "AcDbLayerTableRecord")
                     (cons 2 nombre) '(70 . 0) (cons 62 color) '(6 . "Continuous") (cons 370 grosor)
                     (list -3 (list "AcAecLayerStandard" '(1000 . "") (cons 1000 descripcion)))))))
  T)

(defun nb:tabla (lista)
  ;; Tipo de línea o estilo de texto: solo si no existe (no se pisa el del usuario).
  (if (not (tblobjname (cdr (assoc 0 lista)) (cdr (assoc 2 lista))))
    (entmake lista))
  T)

(defun nb:estilo-cota (lista estilo / e)
  (if (not (tblobjname "DIMSTYLE" (cdr (assoc 2 lista))))
    (entmake (append lista (if (setq e (tblobjname "STYLE" estilo)) (list (cons 340 e))))))
  T)

(defun nb:e (lista etiqueta alternativa / e)
  ;; Una entidad. Si AutoCAD la rechaza: sin tipo de línea, sin estilo, sin datos extendidos,
  ;; o su alternativa.
  (setq e (entmakex lista))
  (if (and (null e) (assoc 6 lista)) (setq e (entmakex (setq lista (vl-remove (assoc 6 lista) lista)))))
  (if (and (null e) (assoc 7 lista)) (setq e (entmakex (setq lista (vl-remove (assoc 7 lista) lista)))))
  (if (and (null e) (assoc -3 lista)) (setq e (entmakex (vl-remove (assoc -3 lista) lista))))
  (cond
    (e (setq nb:*hechas* (1+ nb:*hechas*))
       (if etiqueta (setq nb:*vivienda* (cons e nb:*vivienda*))))
    (alternativa
      (foreach a alternativa (if (entmakex a) (setq nb:*hechas* (1+ nb:*hechas*))))
      (setq nb:*alternativas* (1+ nb:*alternativas*)))
    (T (setq nb:*fallos* (1+ nb:*fallos*)
             nb:*tipos-fallidos* (cons (cdr (assoc 0 lista)) nb:*tipos-fallidos*))))
  T)

(defun nb:detalle (linea)
  ;; Un renglón del detalle de los chequeos (lo que imprime NBDETALLE); se guardan en nb:fin.
  (setq nb:*detalle* (cons linea nb:*detalle*))
  T)

(defun nb:fin (info / v)
  ;; Después de dibujar: guarda el estado y el detalle, agrupa la casa, unidades, grosores y el veredicto.
  (setq nb:*resultado* info)
  (if (cdr (assoc "vit" info))
    (nb:estado-guardar
      (mapcar '(lambda (k) (cons k (nb:texto (cdr (assoc k info)))))
              '("vit" "lote" "regimen" "frente" "nv" "veredicto" "zona" "zona_detalle"))))
  (if nb:*detalle* (nb:detalle-guardar (reverse nb:*detalle*)))
  (nb:agrupar-vivienda)
  (nb:unidades)
  (nb:grosores)
  (foreach v (cdr (assoc "lineas" info)) (nb:decir v))
  T)

(defun nb:error (mensaje)
  (setq nb:*error-motor* mensaje)
  (nb:decir (strcat "NextBrick: " mensaje))
  T)

(defun nb:mensaje (mensaje)
  (nb:decir (strcat "NextBrick: " mensaje))
  T)

;;; ---------------------------------------------------------------------------
;;;  Dibujo: borrar, agrupar, unidades, estado
;;; ---------------------------------------------------------------------------

(defun nb:quitar-grupo (/ d)
  (setq d (cdr (assoc -1 (dictsearch (namedobjdict) "ACAD_GROUP"))))
  (if (and d (dictsearch d nb:*grupo*)) (dictremove d nb:*grupo*)))

(defun nb:borrar-anterior (/ ss i e d f)
  ;; Borra lo NB-* del espacio modelo. En «Hazlo tú» de NBDEMO (nb:*guardar-franja*) la franja de la escena
  ;; (capa NB-DEMO) se queda mientras se mueve la casa: la lámina no cambia de lugar.
  (nb:quitar-grupo)
  (foreach c nb:*capas*
    (if (setq e (tblobjname "LAYER" c))
      (progn (setq d (entget e) f (cdr (assoc 70 d)))
             (if (/= 0 (logand f 5)) (entmod (subst (cons 70 (logand f (~ 5))) (assoc 70 d) d))))))
  (if (setq ss (ssget "_X" (if nb:*guardar-franja*
                               '((8 . "NB-*") (8 . "~NB-DEMO") (410 . "Model"))
                               '((8 . "NB-*") (410 . "Model")))))
    (progn (setq i 0)
           (repeat (sslength ss) (entdel (ssname ss i)) (setq i (1+ i))))))

(defun nb:agrupar-vivienda (/ d g)
  (if nb:*vivienda*
    (progn
      (nb:quitar-grupo)
      (setq d (cdr (assoc -1 (dictsearch (namedobjdict) "ACAD_GROUP"))))
      (setq g (entmakex (append (list '(0 . "GROUP") '(100 . "AcDbGroup")
                                      '(300 . "Vivienda NextBrick: muévala entera y escriba NBVERIFICA")
                                      '(70 . 0) '(71 . 1))
                                (mapcar '(lambda (e) (cons 340 e)) (reverse nb:*vivienda*)))))
      (if (and d g) (dictadd d nb:*grupo* g)))))

(defun nb:solo-nextbrick-p ()
  (null (ssget "_X" '((410 . "Model") (-4 . "<NOT") (8 . "NB-*") (-4 . "NOT>")))))

(defun nb:unidades (/ u)
  (setq u (getvar "INSUNITS"))
  (cond ((= u 6))
        ((nb:solo-nextbrick-p)
         (setvar "INSUNITS" 6)
         (princ "\nNextBrick: el dibujo quedó en metros (INSUNITS = 6)."))
        (T (princ (strcat "\nNextBrick: ojo, este dibujo declara INSUNITS = " (itoa u)
                          " y NextBrick dibuja en metros (1 unidad = 1 m)."))))
  T)

(defun nb:grosores ()
  ;; La lámina distingue el deslinde (0,50 mm) de las cotas (0,13 mm) por el grosor de línea: se
  ;; muestran (LWDISPLAY, del dibujo) si el dibujo es solo de NextBrick; si no, se sugiere.
  (cond ((= 1 (getvar "LWDISPLAY")))
        ((nb:solo-nextbrick-p) (setvar "LWDISPLAY" 1))
        (nb:*un-paso*)                  ; NBMUEVE: una sola línea por paso (la sugerencia ya salió antes)
        (T (princ "\nNextBrick: para ver los grosores de línea de la lámina, active LWDISPLAY (botón Grosor de línea).")))
  T)

(defun nb:trozos (s n / out)
  (while (> (strlen s) n) (setq out (cons (substr s 1 n) out) s (substr s (1+ n))))
  (reverse (cons s out)))

(defun nb:detalle-guardar (lineas / nod xr datos tr)
  ;; Un XRECORD: cada renglón en un código 1 (y su continuación en códigos 3, de a 240 letras).
  ;; Los escapes \U+XXXX se convierten antes de cortar: uno partido en dos trozos quedaría tal cual.
  (setq nod (namedobjdict))
  (if (dictsearch nod nb:*dicc-detalle*) (dictremove nod nb:*dicc-detalle*))
  (foreach l lineas
    (setq tr (nb:trozos (nb:des-escapar l) 240) datos (cons (cons 1 (car tr)) datos))
    (foreach x (cdr tr) (setq datos (cons (cons 3 x) datos))))
  (setq xr (entmakex (append '((0 . "XRECORD") (100 . "AcDbXrecord")) (reverse datos))))
  (if xr (dictadd nod nb:*dicc-detalle* xr)))

(defun nb:detalle-leer (/ d out)
  (if (setq d (dictsearch (namedobjdict) nb:*dicc-detalle*))
    (foreach x d
      (cond ((= (car x) 1) (setq out (cons (cdr x) out)))
            ((and (= (car x) 3) out) (setq out (cons (strcat (car out) (cdr x)) (cdr out)))))))
  (reverse out))

(defun nb:estado-guardar (pares / nod xr)
  (setq nod (namedobjdict))
  (if (dictsearch nod nb:*diccionario*) (dictremove nod nb:*diccionario*))
  (setq xr (entmakex (append '((0 . "XRECORD") (100 . "AcDbXrecord"))
                             (mapcar '(lambda (p) (cons 1 (strcat (car p) "=" (cdr p)))) pares))))
  (if xr (dictadd nod nb:*diccionario* xr)))

(defun nb:estado (/ d out s p)
  ;; (("vit" . "...") ("lote" . "...") ("regimen" . "...") ...) o nil
  (if (setq d (dictsearch (namedobjdict) nb:*diccionario*))
    (foreach x d
      (if (and (= (car x) 1) (setq p (vl-string-search "=" (setq s (cdr x)))))
        (setq out (cons (cons (substr s 1 p) (substr s (+ p 2))) out)))))
  out)

(defun nb:dato (clave estado / v)
  (setq v (cdr (assoc clave estado)))
  (if (and v (/= v "")) v))

;;; ---------------------------------------------------------------------------
;;;  Leer lo dibujado
;;; ---------------------------------------------------------------------------

(defun nb:polilineas (capa / ss i e d z pts cerrada arcos out)
  ;; ((ename cerrada-p puntos-WCS con-arcos-p) ...) de las LWPOLYLINE de una capa del espacio modelo.
  (if (setq ss (ssget "_X" (list '(0 . "LWPOLYLINE") (cons 8 capa) '(410 . "Model"))))
    (progn
      (setq i 0)
      (repeat (sslength ss)
        (setq e (ssname ss i) d (entget e) i (1+ i)
              z (if (assoc 38 d) (cdr (assoc 38 d)) 0.0) pts nil arcos nil)
        (foreach x d
          (cond ((= (car x) 10) (setq pts (cons (trans (list (cadr x) (caddr x) z) e 0) pts)))
                ((and (= (car x) 42) (/= 0.0 (cdr x))) (setq arcos T))))
        (setq pts (reverse pts)
              cerrada (= 1 (logand 1 (cdr (assoc 70 d)))))
        ;; el último vértice repetido sobre el primero también cierra
        (if (and (> (length pts) 3) (< (distance (car pts) (last pts)) 1e-6))
          (setq pts (reverse (cdr (reverse pts))) cerrada T))
        (setq out (cons (list e cerrada pts arcos) out)))))
  (reverse out))

(defun nb:otras-en-capa (capa / ss)
  (if (setq ss (ssget "_X" (list (cons 8 capa) '(410 . "Model")
                                 '(-4 . "<OR") '(0 . "LINE") '(0 . "POLYLINE") '(0 . "ARC") '(-4 . "OR>"))))
    (sslength ss) 0))

(defun nb:area (pts / a p q)
  (setq a 0.0 p (last pts))
  (foreach q pts (setq a (+ a (- (* (car p) (cadr q)) (* (car q) (cadr p)))) p q))
  (abs (/ a 2.0)))

(defun nb:marcada-p (e)
  ;; ¿La polilínea es la que dibujó el motor (trae su XDATA)? Mover, girar o reflejar la conserva:
  ;; así el motor sabe qué fachada tiene ventanas aunque la casa sea un rectángulo.
  (and (assoc -3 (entget e '("NEXTBRICK"))) T))

(defun nb:leer-huella (avisos-sym / ps cerradas abiertas)
  ;; Puntos de la huella o nil (con un mensaje claro). Los avisos se agregan a avisos-sym.
  ;; Deja en nb:*huella-marcada* si la polilínea conserva la marca del motor.
  (setq nb:*huella-marcada* nil)
  (setq ps (nb:polilineas "NB-HUELLA")
        cerradas (vl-remove-if-not 'cadr ps)
        abiertas (vl-remove-if 'cadr ps))
  (cond
    ((and (null ps) (> (nb:otras-en-capa "NB-HUELLA") 0))
     (princ "\nNextBrick: en NB-HUELLA hay líneas o polilíneas antiguas, no una polilínea (LWPOLYLINE).")
     (princ "\n  Únalas en una sola con JUNTAR (JOIN) o PEDIT > Juntar, ciérrela y repita.")
     nil)
    ((null ps)
     (princ "\nNextBrick: no encuentro la vivienda: no hay ninguna polilínea en la capa NB-HUELLA.")
     (princ "\n  Use NBMEJOR para que el motor la vuelva a poner, o NBDIBUJA para empezar de nuevo.")
     nil)
    ((> (length cerradas) 1)
     (princ (strcat "\nNextBrick: hay " (itoa (length cerradas))
                    " polilíneas cerradas en NB-HUELLA y debe haber una sola (¿se copió la casa?)."))
     (princ "\n  Borre las que sobran (o cámbielas de capa) y repita.")
     nil)
    ((null cerradas)
     (princ "\nNextBrick: la polilínea de NB-HUELLA está abierta. Ciérrela (PEDIT > Cerrar, o en")
     (princ "\n  Propiedades: Cerrada = Sí) y repita.")
     nil)
    ((< (length (caddr (car cerradas))) 3)
     (princ "\nNextBrick: la huella tiene menos de 3 vértices: no es una superficie.")
     nil)
    ((< (nb:area (caddr (car cerradas))) 1e-6)
     (princ "\nNextBrick: la huella no tiene superficie (sus vértices están en línea).")
     nil)
    (T
     (if abiertas
       (set avisos-sym (cons (strcat "En NB-HUELLA hay " (itoa (length abiertas))
                                     " polilínea(s) abierta(s) además de la casa: se ignoraron.")
                             (eval avisos-sym))))
     (if (cadddr (car cerradas))
       (set avisos-sym (cons "La huella tiene arcos: se usaron sus cuerdas." (eval avisos-sym))))
     (setq nb:*huella-marcada* (nb:marcada-p (car (car cerradas))))
     (caddr (car cerradas)))))

(defun nb:leer-lote (avisos-sym / cerradas mayor)
  (setq cerradas (vl-remove-if-not 'cadr (nb:polilineas "NB-LOTE")))
  (cond
    ((null cerradas)
     (princ "\nNextBrick: no encuentro el lote: no hay una polilínea cerrada en la capa NB-LOTE.")
     (princ "\n  Use NBDIBUJA (o NBLOTE) para dibujarlo de nuevo.")
     nil)
    (T
     (setq mayor (car cerradas))
     (foreach c (cdr cerradas) (if (> (nb:area (caddr c)) (nb:area (caddr mayor))) (setq mayor c)))
     (if (cdr cerradas)
       (set avisos-sym (cons (strcat "En NB-LOTE hay " (itoa (length cerradas))
                                     " polilíneas cerradas: se usó la de mayor área.")
                             (eval avisos-sym))))
     (caddr mayor))))

;;; ---------------------------------------------------------------------------
;;;  Catálogo (lo escribe el puente en catalogo.lsp) y preguntas
;;; ---------------------------------------------------------------------------

(defun nb:catalogo (tipo / out x)
  ;; (("id" "descripción") ...) de tipo "vit" o "lote"
  (foreach l (nb:leer-lineas (nb:ruta "catalogo.lsp"))
    (setq x (vl-catch-all-apply 'read (list l)))
    (if (and (not (vl-catch-all-error-p x)) (listp x) (equal (car x) tipo))
      (setq out (cons (cdr x) out))))
  (reverse out))

(defun nb:elegir (que opciones defecto / i r n)
  ;; Lista numerada en la línea de comandos; Enter = el valor por defecto.
  (if (null opciones)
    (progn
      (princ (strcat "\nNo tengo la lista de " que " (el puente aún no escribe catalogo.lsp)."))
      (setq r (getstring (strcat "\nEscriba el id de " que (if defecto (strcat " <" defecto ">") "") ": ")))
      (if (= r "") defecto r))
    (progn
      (princ (strcat "\n" (strcase que) " disponibles:"))
      (setq i 0)
      (foreach o opciones
        (princ (strcat "\n  " (itoa (setq i (1+ i))) ". " (car o) "   " (nb:des-escapar (cadr o)))))
      (if (not (assoc defecto opciones)) (setq defecto (car (car opciones))))
      (setq r (getstring (strcat "\nNúmero o id de " que " <" defecto ">: ")))
      (cond ((= r "") defecto)
            ((and (> (setq n (atoi r)) 0) (<= n (length opciones))) (car (nth (1- n) opciones)))
            ((assoc r opciones) r)
            (T (princ (strcat "\nNextBrick: «" r "» no está en la lista.")) nil)))))

(defun nb:pedir-regimen (defecto / r)
  (initget "General Art629")
  (setq r (getkword (strcat "\nRégimen [General/Art629 (densificación predial)] <"
                            (if (= defecto "art_6_2_9") "Art629" "General") ">: ")))
  (cond ((null r) (if defecto defecto "general"))
        ((= r "Art629") "art_6_2_9")
        (T "general")))

;;; ---------------------------------------------------------------------------
;;;  Acciones
;;; ---------------------------------------------------------------------------

(defun nb:pedir-dibujo (accion vit lote regimen extra)
  (if (and vit lote)
    (nb:consultar accion
      (append (list (nb:jpar "vit" (nb:jtxt vit)) (nb:jpar "lote" (nb:jtxt lote))
                    (nb:jpar "regimen" (nb:jtxt (if regimen regimen "general"))))
              extra))))

(defun nb:huella-opcional (/ ps c)
  ;; La huella actual si hay exactamente una cerrada (para informar cuánto se movió), si no nil.
  (setq c (vl-remove-if-not 'cadr (nb:polilineas "NB-HUELLA")))
  (if (= (length c) 1) (caddr (car c))))

(defun nb:verificar (regimen / est avisos hu lo vit lote fr)
  ;; Lee la huella y el lote dibujados y los manda al motor tal como están.
  (setq est (nb:estado) avisos nil)
  (if (and (setq hu (nb:leer-huella 'avisos)) (setq lo (nb:leer-lote 'avisos)))
    (progn
      (setq vit (nb:dato "vit" est) lote (nb:dato "lote" est) fr (nb:dato "frente" est))
      (if (not (and vit lote))
        (princ "\nNextBrick: este dibujo no trae la VIT y el lote guardados; el motor los deduce del lote dibujado."))
      (foreach a (reverse avisos) (princ (strcat "\nNextBrick: aviso: " a)))
      (nb:consultar "verificar"
        (append (nb:extra-pendiente) (list (nb:jpar "vit" (nb:jnulo vit)) (nb:jpar "lote" (nb:jnulo lote))
              (nb:jpar "regimen" (nb:jtxt (cond (regimen) ((nb:dato "regimen" est)) (T "general"))))
              (nb:jpar "frente_arista" (if fr fr "null"))
              (nb:jpar "lote_poligono" (nb:jpts lo))
              (nb:jpar "huella" (nb:jpts hu))
              (nb:jpar "huella_marcada" (if nb:*huella-marcada* "true" "false"))
              (nb:jpar "avisos_cad" (nb:jlista (reverse avisos)))))))))

(defun nb:dibujar-interactivo (/ est p vit lote reg)
  (setq est (nb:estado) p (nb:pendiente-leer))
  (if (and p (= (car p) "dibujar"))
    (progn (princ (strcat "\nNextBrick: pedido pendiente (app web o agente): " (nth 2 p) " en " (nth 3 p) "."))
           (nb:pendiente-ejecutar p))
    (if (and (setq vit (nb:elegir "VIT" (nb:catalogo "vit") (nb:dato "vit" est)))
             (setq lote (nb:elegir "lote" (nb:catalogo "lote") (nb:dato "lote" est))))
      (progn
        (setq reg (nb:pedir-regimen (nb:dato "regimen" est)))
        (nb:pedir-dibujo "dibujar" vit lote reg nil)))))

(defun nb:sin-estado ()
  (princ "\nNextBrick: este dibujo todavía no tiene una vivienda de NextBrick. Use NBDIBUJA."))

;;; ---------------------------------------------------------------------------
;;;  Pedidos pendientes de la app web (HTTP) o de un agente (MCP): pendiente.lsp, una lista de datos
;;; ---------------------------------------------------------------------------

(defun nb:pendiente-leer (/ l x)
  (setq l (car (nb:leer-lineas (nb:ruta "pendiente.lsp"))))
  (if l (setq x (vl-catch-all-apply 'read (list l))))
  (if (and x (not (vl-catch-all-error-p x)) (listp x) (= (type (car x)) 'STR)) x))

(defun nb:pendiente-ejecutar (p / accion)
  ;; p = ("dibujar" "<id>" vit lote regimen [x y giro]) | ("verificar" "<id>") | ("mejor" "<id>") | ("leer" "<id>")
  ;;     | ("mover" "<id>" "direccion" d metros) | ("mover" "<id>" "desplazar" dx dy) | ("mover" "<id>" "mejor")
  (nb:borrar (nb:ruta "pendiente.lsp"))
  (setq accion (car p) nb:*pendiente-id* (cadr p))
  (cond
    ((= accion "dibujar")
     ;; ("dibujar" "<id>" vit lote regimen [x y giro]): con posición, la casa va ahí (pedido de la app)
     (nb:pedir-dibujo "dibujar" (nth 2 p) (nth 3 p) (nth 4 p)
                      (append (nb:extra-pendiente)
                              (if (nth 7 p) (list (nb:jpar "posicion" (nb:jlista (list (nth 5 p) (nth 6 p) (nth 7 p)))))))))
    ((= accion "verificar") (nb:verificar nil))
    ((= accion "mejor") (nb:mejor))
    ((= accion "leer") (nb:leer-para-agente))
    ((= accion "mover") (nb:mover-pendiente p))
    (T (princ (strcat "\nNextBrick: pedido pendiente desconocido: " (nb:texto accion)))))
  (setq nb:*pendiente-id* nil))

(defun nb:extra-pendiente ()
  (if nb:*pendiente-id* (list (nb:jpar "pendiente" (nb:jtxt nb:*pendiente-id*)))))

(defun nb:leer-para-agente (/ avisos hu lo est)
  (setq est (nb:estado) avisos nil hu (nb:leer-huella 'avisos) lo (nb:leer-lote 'avisos))
  (nb:consultar "leer"
    (append (nb:extra-pendiente) (list (nb:jpar "vit" (nb:jnulo (nb:dato "vit" est))) (nb:jpar "lote" (nb:jnulo (nb:dato "lote" est)))
          (nb:jpar "regimen" (nb:jnulo (nb:dato "regimen" est)))
          (nb:jpar "lote_poligono" (if lo (nb:jpts lo) "null"))
          (nb:jpar "huella" (if hu (nb:jpts hu) "null"))
          (nb:jpar "avisos_cad" (nb:jlista (reverse avisos)))))))

;;; ---------------------------------------------------------------------------
;;;  Envoltura de comando: eco, espacio modelo, DESHACER, errores en castellano
;;; ---------------------------------------------------------------------------

(defun nb:deshacer-inicio ()
  ;; Un comando NextBrick = un paso de deshacer.
  ;; - Con DESHACER Auto activo (lo normal), AutoCAD ya deshace un comando LISP entero con un U, salvo
  ;;   lo que quede antes de un (command ...) interno: por eso las esperas (DELAY) y el zoom van antes
  ;;   de tocar el dibujo y después solo hay entmake/entdel/setvar. Aquí UNDO Inicio/Fin no sirve: el
  ;;   Fin cierra el grupo automático del propio comando DESHACER y el nuestro queda abierto («Para
  ;;   retroceder aún más, utilice DESHACER FIN»; probado en AcCoreConsole 2027 para Mac).
  ;; - Con DESHACER Auto desactivado, UNDO Inicio/Fin sí agrupa: se usa.
  (setq nb:*undo* nil)
  (if (and (= 1 (logand 1 (getvar "UNDOCTL"))) (= 0 (logand 4 (getvar "UNDOCTL"))))
    (if (not (vl-catch-all-error-p (vl-catch-all-apply '(lambda () (command "_.UNDO" "_BE")))))
      (setq nb:*undo* T))))

(defun nb:deshacer-fin ()
  (if nb:*undo* (vl-catch-all-apply '(lambda () (command "_.UNDO" "_E"))))
  (setq nb:*undo* nil))

(defun nb:cancelado-p (msg)
  (and msg (wcmatch (strcase msg) "*CANCEL*,*QUIT*,*EXIT*,*BREAK*,*SALIR*,*ABANDON*")))

(defun nb:latido ()
  ;; latido-lisp.txt: NextBrick está cargado en este dibujo y se está usando (el puente lo lee para su estado).
  (if (nb:asegurar-carpeta)
    (nb:escribir (nb:ruta "latido-lisp.txt")
                 (strcat "hora=" (rtos (getvar "CDATE") 2 6) "\nversion=" nb:*version* "\ndibujo=" (getvar "DWGNAME") "\n"))))

(defun nb:comando (fn / *error* eco r)
  (vl-catch-all-apply 'nb:latido nil)
  (setq eco (getvar "CMDECHO") nb:*un-paso* nil nb:*guardar-franja* nil)
  (defun *error* (msg)
    (setq nb:*un-paso* nil nb:*guardar-franja* nil)
    (nb:deshacer-fin)
    (setvar "CMDECHO" eco)
    (if (not (nb:cancelado-p msg)) (princ (strcat "\nNextBrick: algo falló: " msg)))
    (princ))
  (setvar "CMDECHO" 0)
  (if (= (getvar "TILEMODE") 0) (setvar "TILEMODE" 1))   ; se dibuja en el espacio modelo
  (nb:deshacer-inicio)
  (setq r (vl-catch-all-apply fn nil) nb:*un-paso* nil nb:*guardar-franja* nil)
  (nb:deshacer-fin)
  (setvar "CMDECHO" eco)
  (if (vl-catch-all-error-p r)
    (if (nb:cancelado-p (vl-catch-all-error-message r))
      (princ "\nNextBrick: cancelado.")
      (princ (strcat "\nNextBrick: algo falló: " (vl-catch-all-error-message r)
                     ". Si quedó algo a medias, U (o Cmd+Z) lo deshace."))))
  (princ))

;;; ---------------------------------------------------------------------------
;;;  NBDEMO: la demo guiada, escena por escena (las escenas las arma el puente: demo.py)
;;; ---------------------------------------------------------------------------

(defun nb:demo-borrar (/ e d f ss i)
  ;; Borra la franja y las miniaturas de NBDEMO (capa NB-DEMO). La lámina no se toca.
  (if (setq e (tblobjname "LAYER" "NB-DEMO"))
    (progn (setq d (entget e) f (cdr (assoc 70 d)))
           (if (/= 0 (logand f 5)) (entmod (subst (cons 70 (logand f (~ 5))) (assoc 70 d) d)))))
  (if (setq ss (ssget "_X" '((8 . "NB-DEMO"))))
    (progn (setq i 0)
           (repeat (sslength ss) (entdel (ssname ss i)) (setq i (1+ i))))))

(defun nb:huella-unica (/ c)
  ;; (puntos marcada-p) de la casa si hay una sola polilínea cerrada en NB-HUELLA; si no, nil (sin mensajes).
  (setq c (vl-remove-if-not 'cadr (nb:polilineas "NB-HUELLA")))
  (if (and (= (length c) 1) (>= (length (caddr (car c))) 3))
    (list (caddr (car c)) (nb:marcada-p (car (car c))))))

(defun nb:lote-opcional (/ c mayor)
  ;; Los puntos del lote dibujado (la polilínea cerrada más grande de NB-LOTE), o nil (sin mensajes).
  (setq c (vl-remove-if-not 'cadr (nb:polilineas "NB-LOTE")))
  (if c
    (progn (setq mayor (car c))
           (foreach x (cdr c) (if (> (nb:area (caddr x)) (nb:area (caddr mayor))) (setq mayor x)))
           (caddr mayor))))

(defun nb:demo-valor (clave) (cdr (assoc clave nb:*resultado*)))

(defun nb:demo-pedir (n fase / est hu lo fr)
  ;; Pide al puente la escena n (fase) con lo que hay dibujado. T si llegó la escena.
  (setq est (nb:estado) hu (nb:huella-unica) lo (nb:lote-opcional) fr (nb:dato "frente" est)
        nb:*resultado* nil nb:*error-motor* nil)
  (and (nb:consultar "demo"
         (list (nb:jpar "escena" (itoa n)) (nb:jpar "fase" (itoa fase))
               (nb:jpar "vit" (nb:jnulo (nb:dato "vit" est))) (nb:jpar "lote" (nb:jnulo (nb:dato "lote" est)))
               (nb:jpar "regimen" (nb:jnulo (nb:dato "regimen" est)))
               (nb:jpar "frente_arista" (if fr fr "null"))
               (nb:jpar "zona" (nb:jnulo (nb:dato "zona" est)))
               (nb:jpar "lote_poligono" (if lo (nb:jpts lo) "null"))
               (nb:jpar "huella" (if hu (nb:jpts (car hu)) "null"))
               (nb:jpar "huella_marcada" (if (cadr hu) "true" "false"))))
       (null nb:*error-motor*)
       (nb:demo-valor "demo")))

(defun nb:demo-respuesta (s)
  ;; Lo que escribió el presentador: "" sigue, "S" sale, "4" va a la escena 4, "?" no se entendió.
  (setq s (strcase (vl-string-trim " \t" (if s s ""))))
  (cond ((= s "") "")
        ((member s '("S" "SALIR" "FIN")) "S")
        ((and (> (atoi s) 0) (= (itoa (atoi s)) s)) s)
        (T "?")))

(defun nb:demo-pausa (/ linea r)
  ;; La pausa de la escena. Devuelve "" (seguir), "S" (salir), "N" (seguir sin mover) o el número de escena.
  (setq linea (nb:des-escapar (nb:texto (nb:demo-valor "demo_linea"))))
  (if (= (nb:demo-valor "demo_pausa") "mover")
    (progn
      ;; «Hazlo tú»: el bucle de NBMUEVE (I, D, F, C, G, M; L con un clic). Avanzar (o Enter sin haberla movido)
      ;; sigue: si se movió, la escena muestra dónde quedó; si no, pasa a la próxima. S sale de la demo.
      (princ (strcat "\n" linea))
      (setq r (nb:mover-bucle T))
      (cond ((= (type r) 'STR) r)
            ((> r 0) "")
            (T "N")))
    (progn
      (while (= "?" (setq r (nb:demo-respuesta (getstring (strcat "\n" linea)))))
        (princ "\nNextBrick: Enter sigue, un número va a esa escena, S (o Esc) sale."))
      r)))

(defun nb:demo-ver-detalle (/ z)
  ;; La escena del detalle: enciende NB-DETALLE y encuadra lámina, detalle y franja.
  (if (tblobjname "LAYER" "NB-DETALLE") (command "_.-LAYER" "_ON" "NB-DETALLE" ""))
  (if (setq z (nb:demo-valor "encuadre_detalle"))
    (command "_.ZOOM" "_W" (list (car z) (cadr z)) (list (caddr z) (cadddr z)))))

(defun nb:demo-guardar (n fase)
  ;; Para las pruebas: con nb:*demo-dxf* (una carpeta) guarda un DXF de cada escena antes de la pausa.
  (if nb:*demo-dxf*
    (command "_.DXFOUT" (strcat nb:*demo-dxf* "/escena-" (itoa n) "-" (itoa fase) ".dxf") "_V" "2010" "16")))

(defun nb:demo-bucle (n / fase p total fases)
  (setq fase 1)
  (while n
    (if (not (nb:demo-pedir n fase))
      (progn (princ "\nNextBrick: la demo se detuvo: el puente no devolvió la escena.") (setq n nil))
      (progn
        (setq total (nb:demo-valor "demo_total") fases (nb:demo-valor "demo_fases"))
        (if (nb:demo-valor "demo_saltar")
          (setq p "N")
          (progn
            (if (nb:demo-valor "demo_detalle") (nb:demo-ver-detalle))
            (nb:demo-guardar n fase)
            (setq p (nb:demo-pausa))))
        (cond
          ((= p "S") (setq n nil))
          ((> (atoi p) 0)
           (if (<= (atoi p) total)
             (setq n (atoi p) fase 1)
             (princ (strcat "\nNextBrick: la demo tiene " (itoa total) " escenas."))))
          ((and (= p "") (< fase fases)) (setq fase (1+ fase)))
          ((< n total) (setq n (1+ n) fase 1))
          (T (setq n nil)))))))

(defun nb:demo-final (/ est e z)
  ;; Sin la franja, encuadra la lámina (con el detalle, si quedó encendido).
  (setq est (nb:estado) e (tblobjname "LAYER" "NB-DETALLE"))
  (if (setq z (nb:zona (nb:dato (if (and e (not (minusp (cdr (assoc 62 (entget e)))))) "zona_detalle" "zona") est)))
    (vl-catch-all-apply
      '(lambda () (command "_.ZOOM" "_W" (list (car z) (cadr z)) (list (caddr z) (cadddr z)))))))

(defun nb:demo (/ s r)
  (setq s (nb:demo-respuesta
            (getstring "\nNBDEMO: demo guiada. Enter para empezar (o el número de escena; S o Esc para salir): ")))
  (if (= s "S")
    (princ "\nNextBrick: demo cancelada.")
    (progn
      ;; una marca de DESHACER: «DESHACER Retorno» (UNDO Back) vuelve al dibujo de antes de la demo
      (if (not nb:*undo*) (vl-catch-all-apply '(lambda () (command "_.UNDO" "_M"))))
      (setq r (vl-catch-all-apply 'nb:demo-bucle (list (if (> (atoi s) 0) (atoi s) 1))))
      (nb:demo-borrar)                  ; Esc o fin: la franja y las miniaturas se van, la lámina queda
      (nb:demo-final)
      (cond
        ((not (vl-catch-all-error-p r))
         (princ "\nNextBrick: fin de la demo. La lámina queda como en la última escena; NBDEMO la repite."))
        ((nb:cancelado-p (vl-catch-all-error-message r))
         (princ "\nNextBrick: demo terminada (Esc). La lámina queda como en la última escena."))
        (T (princ (strcat "\nNextBrick: la demo se detuvo: " (vl-catch-all-error-message r)))))))
  T)

;;; ---------------------------------------------------------------------------
;;;  NBMUEVE (también MOVEBUILDING y NBMOVER): mover la casa por pasos y verificarla en cada paso
;;; ---------------------------------------------------------------------------
;;;  Cada paso manda al puente la acción «mover» con lo mismo que NBVERIFICA (el lote y la casa tal como
;;;  están dibujados) y el movimiento. El puente mueve la casa en los términos del lote (izquierda y derecha
;;;  a lo largo del frente, fondo y calle alejándose o acercándose a la calle; ver mover.py), la verifica
;;;  como NBVERIFICA y redibuja la lámina; la línea de comandos recibe una sola línea con el veredicto.
;;;  DESHACER: AutoCAD (probado en AcCoreConsole 2027 para Mac) corta los grupos de deshacer de un comando
;;;  LISP en cada (command ...) interno, y entre dos (command ...) seguidos queda un grupo vacío (un U que no
;;;  hace nada). Por eso un paso hace exactamente UN (command ...) antes de tocar el dibujo (el ZOOM, si la
;;;  casa sale de la vista, o un DELAY de 1 ms: ver nb:inicio) y espera al puente sin DELAY (nb:*un-paso*):
;;;  así cada paso es un grupo y U vuelve un paso atrás.

(defun nb:metros (x / c d s)
  ;; 0.5 → "0,5 m"; 1.0 → "1 m"; 2.25 → "2,25 m"
  (setq c (fix (+ (* (abs x) 100.0) 0.5)) d (rem c 100)
        s (strcat (if (minusp x) "-" "") (itoa (/ c 100))))
  (if (> d 0) (setq s (strcat s "," (vl-string-right-trim "0" (strcat (if (< d 10) "0" "") (itoa d))))))
  (strcat s " m"))

(defun nb:leer-metros (s / n)
  ;; "0,5", "0.5", "2", "4 m" → los metros (más de 0 y hasta 100), o nil.
  (setq s (vl-string-trim " \t" (strcase (if s s "") T)))
  (if (and (> (strlen s) 1) (= (substr s (strlen s)) "m"))
    (setq s (vl-string-trim " \t" (substr s 1 (1- (strlen s))))))
  (setq s (vl-string-translate "," "." s))
  (if (and (/= s "") (setq n (distof s 2)) (> n 0.0) (<= n 100.0)) n))

(defun nb:pedir-paso (/ s n)
  (setq s (getstring (strcat "\nPaso en metros (0,5 / 1 / 2 / 4) <" (vl-string-right-trim " m" (nb:metros nb:*paso-m*))
                             ">: ")))
  (cond ((= s ""))
        ((setq n (nb:leer-metros s)) (setq nb:*paso-m* n))
        (T (princ (strcat "\nNextBrick: «" s "» no es un paso: escriba los metros, por ejemplo 0,5 o 2 (hasta 100)."))))
  (princ (strcat "\nNextBrick: cada paso mueve la casa " (nb:metros nb:*paso-m*) ".")))

(defun nb:centro (pts / a cx cy p f)
  ;; Centro (centroide) de un polígono, en las coordenadas de sus puntos.
  (setq a 0.0 cx 0.0 cy 0.0 p (last pts))
  (foreach q pts
    (setq f (- (* (car p) (cadr q)) (* (car q) (cadr p)))
          a (+ a f) cx (+ cx (* (+ (car p) (car q)) f)) cy (+ cy (* (+ (cadr p) (cadr q)) f)) p q))
  (if (> (abs a) 1e-9) (list (/ cx (* 3.0 a)) (/ cy (* 3.0 a)) 0.0) (car pts)))

(defun nb:vista (/ sz h w c r)
  ;; Las 4 esquinas de lo que se ve en pantalla, en coordenadas del dibujo (WCS); nil si no se sabe. El
  ;; puente no vuelve a encuadrar si la casa movida sigue dentro (se respeta el zoom del usuario).
  (setq r (vl-catch-all-apply
            '(lambda ()
               (setq sz (getvar "SCREENSIZE") h (/ (getvar "VIEWSIZE") 2.0))
               (if (and (listp sz) (> (cadr sz) 0) (> h 0))
                 (progn
                   (setq w (* h (/ (float (car sz)) (cadr sz))) c (trans (getvar "VIEWCTR") 1 2))
                   (mapcar '(lambda (d) (trans (list (+ (car c) (* (car d) w)) (+ (cadr c) (* (cadr d) h)) (caddr c)) 2 0))
                           '((-1 -1) (1 -1) (1 1) (-1 1))))))))
  (if (vl-catch-all-error-p r) nil r))

(defun nb:primero-dibuje ()
  (princ "\nNextBrick: Primero dibuje con NBDIBUJA (este dibujo todavía no tiene una vivienda de NextBrick)."))

(defun nb:mover-json (mov)
  (strcat "{"
          (cond ((= (car mov) "direccion")
                 (strcat (nb:jpar "direccion" (nb:jtxt (cadr mov))) ", " (nb:jpar "metros" (nb:num (caddr mov)))))
                ((= (car mov) "girar") (nb:jpar "girar" (nb:num (cadr mov))))
                ((= (car mov) "ver") (nb:jpar "ver" "true"))
                ((= (car mov) "desplazar")
                 (strcat (nb:jpar "dx" (nb:num (cadr mov))) ", " (nb:jpar "dy" (nb:num (caddr mov)))))
                (T (nb:jpar "mejor" "true")))
          "}"))

(defun nb:mover-consultar (est mov hu lo avisos / fr v r)
  ;; Pide el paso al puente (acción «mover»): mueve, verifica como NBVERIFICA y redibuja. T si redibujó.
  (setq fr (nb:dato "frente" est) v (nb:vista) nb:*un-paso* T)
  (setq r (nb:consultar "mover"
            (append (nb:extra-pendiente)
                    (list (nb:jpar "vit" (nb:jnulo (nb:dato "vit" est)))
                          (nb:jpar "lote" (nb:jnulo (nb:dato "lote" est)))
                          (nb:jpar "regimen" (nb:jtxt (cond ((nb:dato "regimen" est)) (T "general"))))
                          (nb:jpar "frente_arista" (if fr fr "null"))
                          (nb:jpar "lote_poligono" (if lo (nb:jpts lo) "null"))
                          (nb:jpar "huella" (if hu (nb:jpts hu) "null"))
                          (nb:jpar "huella_marcada" (if (and hu nb:*huella-marcada*) "true" "false"))
                          (nb:jpar "avisos_cad" (nb:jlista (reverse avisos)))
                          (nb:jpar "vista" (if v (nb:jpts v) "null"))
                          (nb:jpar "en_demo" (if nb:*guardar-franja* "true" "false"))
                          (nb:jpar "mover" (nb:mover-json mov))))))
  (setq nb:*un-paso* nil)
  (and r (null nb:*error-motor*)))

(defun nb:mover-al-entrar (/ est u espera)
  ;; Al entrar a NBMUEVE: el puente dice el veredicto de partida y si en este lote cabe en alguna posición (lo
  ;; decide el motor). Sin dibujar ni (command ...): los pasos de DESHACER quedan igual. Solo si el puente da
  ;; señales, y esperando a lo más 3 s (si no contesta, el primer paso lo dirá igual).
  (if (nb:puente-vivo-p)
    (progn
      (setq est (nb:estado) u (nb:huella-unica) nb:*huella-marcada* (cadr u)
            espera nb:*espera-s* nb:*espera-s* (min 3 nb:*espera-s*))
      (vl-catch-all-apply 'nb:mover-consultar (list est '("ver") (car u) (nb:lote-opcional) nil))
      (setq nb:*espera-s* espera nb:*sin-respuesta* nil))))

(defun nb:mover-paso (mov / est avisos hu lo)
  ;; Un paso: mov = ("direccion" "izquierda" metros) | ("girar" grados) | ("desplazar" dx dy) | ("mejor").
  ;; T si el motor lo verificó y redibujó la lámina. Sin casa o sin lote lo dice y no pregunta al motor (salvo
  ;; un pedido de la app: se le pregunta igual, para que la app reciba el error).
  (setq est (nb:estado) avisos nil nb:*sin-respuesta* nil)
  (cond
    ((null (nb:dato "vit" est))
     (nb:primero-dibuje)
     (if nb:*pendiente-id* (nb:mover-consultar est mov nil nil nil))
     nil)
    ((= (car mov) "mejor") (nb:mover-consultar est mov (nb:huella-opcional) nil nil))
    ((and (setq hu (nb:leer-huella 'avisos)) (setq lo (nb:leer-lote 'avisos)))
     (nb:mover-consultar est mov hu lo avisos))
    (T
     (princ "\n  En NBMUEVE, M (Mejor) pone la casa donde mejor cumple; desde ahí se puede volver a mover.")
     (if nb:*pendiente-id* (nb:mover-consultar est mov nil nil nil))
     nil)))

(defun nb:mover-op (op / hu c p)
  ;; Una opción del bucle que mueve la casa. T si el motor la verificó donde quedó.
  (cond
    ((member op '("Izquierda" "Derecha" "Fondo" "Calle"))
     (nb:mover-paso (list "direccion" (strcase op T) nb:*paso-m*)))
    ((= op "Girar") (nb:mover-paso '("girar" 90.0)))
    ((= op "Mejor") (nb:mover-paso '("mejor")))
    ((setq hu (nb:huella-unica))
     ;; cLic: el centro de la casa va donde se hace clic (con una línea elástica desde el centro)
     (setq c (nb:centro (car hu)))
     (setq p (getpoint (trans c 0 1) "\nHaga clic donde quiere el centro de la casa (Enter: no moverla): "))
     (if p
       (progn (setq p (trans p 1 0))
              (nb:mover-paso (list "desplazar" (- (car p) (car c)) (- (cadr p) (cadr c)))))))
    (T (nb:mover-paso '("desplazar" 0.0 0.0)))))        ; sin casa: nb:mover-paso dice qué pasa

(defun nb:mover-bucle (en-demo / op ult fin n)
  ;; El bucle de NBMUEVE: una letra y Enter por paso; Enter solo repite la última dirección. Devuelve cuántos
  ;; pasos verificó el motor. S siempre sale, y el prompt lo dice. En NBDEMO («Hazlo tú», en-demo = T) hay
  ;; además «Avanzar» (A, y lo que hace Enter mientras no se haya movido): sigue con la demo; S sale de la
  ;; demo (se devuelve "S") y un número salta a esa escena (se devuelve ese texto).
  (setq ult (if en-demo "Avanzar" "Izquierda") n 0 fin nil nb:*sin-respuesta* nil nb:*guardar-franja* en-demo)
  (while (not fin)
    (initget (if en-demo 128 0)
             (strcat "Izquierda Derecha Fondo Calle Girar Paso Mejor cLic " (if en-demo "Avanzar " "") "Salir"))
    (setq op (getkword (strcat "\nMover la vivienda (" (if en-demo "A sigue la demo, S sale" "S sale")
                               "): [Izquierda/Derecha/Fondo/Calle/Girar/Paso/Mejor/cLic/"
                               (if en-demo "Avanzar/" "") "Salir] <" ult ">: ")))
    (if (null op) (setq op ult))
    (cond
      ((= op "Avanzar") (setq fin T))
      ((= op "Salir") (setq fin T n (if en-demo "S" n)))
      ((= op "Paso") (nb:pedir-paso))
      ((member op '("Izquierda" "Derecha" "Fondo" "Calle" "Girar" "Mejor" "cLic"))
       (if (member op '("Izquierda" "Derecha" "Fondo" "Calle" "Girar")) (setq ult op))
       (if (nb:mover-op op)
         (progn (setq n (1+ n))
                ;; para las pruebas de NBDEMO: un DXF de cada paso de «Hazlo tú» (ver nb:demo-guardar)
                (if (and en-demo nb:*demo-dxf*)
                  (command "_.DXFOUT" (strcat nb:*demo-dxf* "/mover-" (itoa n) ".dxf") "_V" "2010" "16"))))
       (if nb:*sin-respuesta* (setq fin T)))
      ((and en-demo (> (atoi op) 0) (= (itoa (atoi op)) (vl-string-trim " " op))) (setq fin T n (itoa (atoi op))))
      (T (princ (strcat "\nNextBrick: I, D, F o C mueve la casa; G la gira; P cambia el paso; M, a la mejor posición; "
                        "L, con un clic; " (if en-demo "A sigue con la demo; S sale de la demo." "S termina."))))))
  (setq nb:*guardar-franja* nil)
  n)

(defun nb:mover (/ est r)
  (setq est (nb:estado))
  (cond
    ((null (nb:dato "vit" est)) (nb:primero-dibuje))
    ((not (nb:puente-vivo-p))
     (princ "\nNextBrick: el puente no da señales, y sin él no puedo verificar la casa en cada paso.")
     (princ "\n  Inícielo en la Terminal:  cd <carpeta del repo>/cad && uv run python autocad/puente.py")
     (princ (strcat "\n  y vuelva a escribir NBMUEVE. Carpeta de intercambio: " (nb:carpeta))))
    (T
     ;; una marca de DESHACER: «DESHACER Retorno» (UNDO Back) vuelve a antes de NBMUEVE; U, un paso
     (if (not nb:*undo*) (vl-catch-all-apply '(lambda () (command "_.UNDO" "_M"))))
     (princ (strcat "\nNextBrick: cada paso mueve la casa " (nb:metros nb:*paso-m*)
                    " (P lo cambia) y el motor la vuelve a calcular ahí: veredicto, qué cambió y si cabe. S o Esc: terminar."))
     (if (not (nb:leer-huella 'r))
       (princ "\n  En NBMUEVE, M (Mejor) pone la casa donde mejor cumple; desde ahí se puede volver a mover."))
     (nb:mover-al-entrar)
     (setq r (vl-catch-all-apply 'nb:mover-bucle (list nil)))
     (cond
       ((and (vl-catch-all-error-p r) (not (nb:cancelado-p (vl-catch-all-error-message r))))
        (princ (strcat "\nNextBrick: NBMUEVE se detuvo: " (vl-catch-all-error-message r))))
       (nb:*sin-respuesta*)              ; nb:consultar ya dijo qué hacer
       (T (princ "\nNextBrick: listo, la casa quedó ahí. U deshace el último paso; DESHACER Retorno, todo NBMUEVE.")))))
  T)

(defun nb:mover-pendiente (p / tipo)
  ;; Un pedido de la app (POST /autocad/mover): ("mover" "<id>" "direccion" "izquierda" "1.0000"),
  ;; ("mover" "<id>" "desplazar" "dx" "dy") o ("mover" "<id>" "mejor").
  (setq tipo (nth 2 p))
  (cond
    ((= tipo "direccion") (nb:mover-paso (list "direccion" (nb:texto (nth 3 p)) (atof (nb:texto (nth 4 p))))))
    ((= tipo "desplazar") (nb:mover-paso (list "desplazar" (atof (nb:texto (nth 3 p))) (atof (nb:texto (nth 4 p))))))
    ((= tipo "mejor") (nb:mover-paso '("mejor")))
    (T (princ (strcat "\nNextBrick: pedido de mover desconocido: " (nb:texto tipo))))))

;;; ---------------------------------------------------------------------------
;;;  NBESCUCHA: AutoCAD atiende solo los pedidos de la app web (o de un agente) hasta Esc
;;; ---------------------------------------------------------------------------
;;;  Mientras escucha: el latido escucha.txt cada segundo (el puente le dice a la app «AutoCAD escucha»), una
;;;  franja grande arriba de la lámina (capa NB-ESCUCHA: «AutoCAD está escuchando a la app · Esc para volver a
;;;  usarlo») y, en la línea de comandos, cómo salir. AutoCAD queda libre de nuevo con cualquiera de estas:
;;;    Esc                 el error de cancelación, o DELAY que vuelve antes de tiempo (en la ventana, Esc puede
;;;                        cortar DELAY sin que AutoLISP reciba un error: se mide cuánto duró)
;;;    soltar.txt          «Soltar AutoCAD» en la app (POST /autocad/soltar), o el puente que se apaga con Ctrl+C
;;;    fin-escucha         el pedido de siempre en pendiente.lsp
;;;    el puente se apagó  sin latido en puente.txt (se mira cada 3 s)
;;;    sin pedidos         nb:*escucha-libre-s* segundos (60 por omisión) sin pedidos de la app
;;;  Al salir, se borran el latido y la franja, pase lo que pase.

(defun nb:escucha-latido ()
  ;; escucha.txt al día = AutoCAD está escuchando (el puente se lo dice a la app).
  (nb:escribir (nb:ruta "escucha.txt") (strcat (rtos (getvar "CDATE") 2 6) " " (getvar "DWGNAME"))))

(defun nb:escucha-franja-borrar (/ ss i)
  (if (setq ss (ssget "_X" '((8 . "NB-ESCUCHA"))))
    (progn (setq i 0)
           (repeat (sslength ss) (entdel (ssname ss i)) (setq i (1+ i))))))

(setq nb:*escucha-texto* "AutoCAD está escuchando a la app · Esc para volver a usarlo")

(defun nb:escucha-franja (/ z v x0 y0 x1 y1 h ancho)
  ;; La franja de NBESCUCHA: un texto grande, naranja sobre fondo oscuro, arriba a la izquierda de la lámina (lo
  ;; que encuadra NextBrick) o de lo que se ve si el dibujo no tiene lámina. Se rehace después de cada pedido.
  (nb:escucha-franja-borrar)
  (cond ((setq z (nb:zona (nb:dato "zona" (nb:estado))))
         (setq x0 (car z) y0 (cadr z) x1 (caddr z) y1 (cadddr z)))
        ((setq v (nb:vista))
         (setq x0 (apply 'min (mapcar 'car v)) y0 (apply 'min (mapcar 'cadr v))
               x1 (apply 'max (mapcar 'car v)) y1 (apply 'max (mapcar 'cadr v)))))
  (if (and x0 (> (- x1 x0) 0) (> (- y1 y0) 0))
    (progn
      (setq ancho (- x1 x0)
            h (min (* 0.03 (max ancho (- y1 y0))) (/ (* 0.9 ancho) (* 0.62 (strlen nb:*escucha-texto*)))))
      (nb:capa "NB-ESCUCHA" 30 25 "NBESCUCHA: AutoCAD escucha a la app (se borra al salir)")
      (or (entmakex (list '(0 . "MTEXT") '(100 . "AcDbEntity") '(8 . "NB-ESCUCHA") '(62 . 30) '(100 . "AcDbMText")
                          (list 10 (+ x0 (* 0.5 h)) (- y1 (* 0.5 h)) 0.0) (cons 40 h) (cons 41 (* 0.95 ancho))
                          '(71 . 1) (cons 1 nb:*escucha-texto*) '(90 . 1) '(63 . 250) '(45 . 1.5)))
          (entmakex (list '(0 . "TEXT") '(8 . "NB-ESCUCHA") '(62 . 30) (list 10 (+ x0 h) (- y1 (* 1.5 h)) 0.0)
                          (cons 40 h) (cons 1 nb:*escucha-texto*)))))))

(defun nb:escuchar-bucle (/ p motivo r t0 tl tp tv t1 dt)
  ;; Devuelve por qué terminó: "esc", "soltar", "puente", "libre", "maximo" o el mensaje de un error.
  (setq t0 (getvar "MILLISECS") tl t0 tp t0 tv t0)
  (while (not motivo)
    (cond
      ((findfile (nb:ruta "soltar.txt"))
       (nb:borrar (nb:ruta "soltar.txt"))
       (setq motivo "soltar"))
      ((setq p (nb:pendiente-leer))
       (if (= (car p) "fin-escucha")
         (progn (nb:borrar (nb:ruta "pendiente.lsp")) (setq motivo "soltar"))
         (progn
           (princ (strcat "\nNextBrick: pedido de la app: " (car p) "."))
           (nb:pendiente-ejecutar p)
           (setq nb:*escucha-n* (1+ nb:*escucha-n*) tp (getvar "MILLISECS"))
           (vl-catch-all-apply 'nb:escucha-franja nil)
           (redraw)
           (princ "\nNextBrick: escuchando la app... (Esc para volver a usar AutoCAD)")))))
    (if (not motivo)
      (progn
        (setq t1 (getvar "MILLISECS")
              r (vl-catch-all-apply '(lambda () (command "_.DELAY" nb:*escucha-ms*)))
              dt (- (getvar "MILLISECS") t1))
        (cond
          ((vl-catch-all-error-p r)
           (setq motivo (if (nb:cancelado-p (vl-catch-all-error-message r)) "esc" (vl-catch-all-error-message r))))
          ((and (>= dt 0) (< dt (/ nb:*escucha-ms* 4))) (setq motivo "esc"))  ; Esc cortó DELAY sin error
          ((and nb:*escucha-max-s* (> (- (getvar "MILLISECS") t0) (* 1000 nb:*escucha-max-s*)))
           (setq motivo "maximo"))
          ((and nb:*escucha-libre-s* (> nb:*escucha-libre-s* 0)
                (> (- (getvar "MILLISECS") tp) (* 1000 nb:*escucha-libre-s*)))
           (setq motivo "libre"))
          ((> (- (getvar "MILLISECS") tv) 3000)
           (setq tv (getvar "MILLISECS"))
           (if (not (nb:puente-vivo-p)) (setq motivo "puente"))))
        (if (and (not motivo) (> (abs (- (getvar "MILLISECS") tl)) 1000))
          (progn (nb:escucha-latido) (setq tl (getvar "MILLISECS")))))))
  motivo)

(defun nb:escuchar (/ r)
  (if (vl-catch-all-error-p (vl-catch-all-apply '(lambda () (command "_.DELAY" 1))))
    (princ "\nNextBrick: NBESCUCHA necesita el comando DELAY de AutoCAD y aquí no responde: usa NBRUN.")
    (progn
      (nb:asegurar-carpeta)
      (nb:borrar (nb:ruta "soltar.txt"))  ; un «soltar» viejo no corta esta escucha
      (setq nb:*escucha-n* 0)
      (nb:escucha-latido)
      (vl-catch-all-apply 'nb:escucha-franja nil)
      (redraw)
      (if nb:*escucha-dxf* (vl-catch-all-apply '(lambda () (command "_.DXFOUT" nb:*escucha-dxf* "_V" "2010" "16"))))
      (princ "\nNextBrick: AutoCAD escucha a la app: cada «Abrir en AutoCAD» se dibuja solo, sin escribir nada.")
      (princ "\n  Mientras escucha, la línea de comandos está ocupada: para usar otro comando, pulsa Esc.")
      (princ "\n  También lo suelta «Soltar AutoCAD» en la app")
      (if (and nb:*escucha-libre-s* (> nb:*escucha-libre-s* 0))
        (princ (strcat ", y solo, tras " (itoa (fix nb:*escucha-libre-s*)) " s sin pedidos.")) (princ "."))
      (princ "\nNextBrick: escuchando la app... (Esc para volver a usar AutoCAD)")
      ;; pase lo que pase adentro (Esc a mitad de un dibujo, un error), se borran el latido y la franja
      (setq r (vl-catch-all-apply 'nb:escuchar-bucle nil) nb:*pendiente-id* nil)
      (nb:borrar (nb:ruta "escucha.txt"))
      (vl-catch-all-apply 'nb:escucha-franja-borrar nil)
      (redraw)
      (cond
        ((vl-catch-all-error-p r)
         (if (not (nb:cancelado-p (vl-catch-all-error-message r)))
           (princ (strcat "\nNextBrick: NBESCUCHA se detuvo: " (vl-catch-all-error-message r)))))
        ((= r "soltar") (princ "\nNextBrick: la app soltó AutoCAD («Soltar AutoCAD», o el puente se apagó)."))
        ((= r "puente") (princ "\nNextBrick: el puente no da señales: dejo de escuchar."))
        ((= r "libre")
         (princ (strcat "\nNextBrick: " (itoa (fix nb:*escucha-libre-s*)) " s sin pedidos de la app: dejo de escuchar.")))
        ((= r "maximo") (princ "\nNextBrick: NBESCUCHA llegó a su tiempo máximo."))
        ((and r (/= r "esc")) (princ (strcat "\nNextBrick: NBESCUCHA se detuvo: " r))))
      (princ (strcat "\nNextBrick: dejé de escuchar a la app (" (itoa nb:*escucha-n*) " pedido(s) atendidos). "
                     "AutoCAD vuelve a ser tuyo; NBESCUCHA escucha de nuevo."))))
  T)

;;; ---------------------------------------------------------------------------
;;;  Comandos
;;; ---------------------------------------------------------------------------

(defun c:NBDIBUJA () (nb:comando 'nb:dibujar-interactivo))

(defun c:NBVERIFICA () (nb:comando '(lambda () (nb:verificar nil))))

(defun c:NBREGIMEN ()
  (nb:comando
    '(lambda (/ est nuevo)
       (setq est (nb:estado))
       (if (null (nb:dato "vit" est))
         (nb:sin-estado)
         (progn
           (setq nuevo (if (= (nb:dato "regimen" est) "art_6_2_9") "general" "art_6_2_9"))
           (princ (strcat "\nNextBrick: régimen → "
                          (if (= nuevo "general") "norma general (plan regulador + OGUC)"
                                                  "densificación predial (OGUC art. 6.2.9)")))
           (if (nb:huella-opcional)
             (nb:verificar nuevo)
             (nb:pedir-dibujo "dibujar" (nb:dato "vit" est) (nb:dato "lote" est) nuevo nil)))))))

(defun c:NBLOTE ()
  (nb:comando
    '(lambda (/ est vit lote)
       (setq est (nb:estado))
       (if (and (setq vit (cond ((nb:dato "vit" est)) (T (car (car (nb:catalogo "vit"))))))
                (setq lote (nb:elegir "lote" (nb:catalogo "lote") (nb:dato "lote" est))))
         (nb:pedir-dibujo "dibujar" vit lote (nb:dato "regimen" est) nil)))))

(defun c:NBVIT ()
  (nb:comando
    '(lambda (/ est vit lote)
       (setq est (nb:estado))
       (if (and (setq vit (nb:elegir "VIT" (nb:catalogo "vit") (nb:dato "vit" est)))
                (setq lote (cond ((nb:dato "lote" est)) (T (nb:elegir "lote" (nb:catalogo "lote") nil)))))
         (nb:pedir-dibujo "dibujar" vit lote (nb:dato "regimen" est) nil)))))

(defun nb:mejor (/ est hu)
  (setq est (nb:estado))
  (if (null (nb:dato "vit" est))
    (nb:sin-estado)
    (progn
      (setq hu (nb:huella-opcional))
      (nb:pedir-dibujo "mejor" (nb:dato "vit" est) (nb:dato "lote" est) (nb:dato "regimen" est)
                       (append (if hu (list (nb:jpar "huella" (nb:jpts hu)))) (nb:extra-pendiente))))))

(defun c:NBMEJOR () (nb:comando 'nb:mejor))

(defun nb:zona (s / z)
  ;; "(x0 y0 x1 y1)" guardado en el estado → lista de 4 números, o nil.
  (if (and s (setq z (vl-catch-all-apply 'read (list s))) (not (vl-catch-all-error-p z))
           (= (type z) 'LIST) (= 4 (length z)) (vl-every 'numberp z))
    z))

(defun nb:detalle-alternar (/ e est z)
  ;; Enciende la capa NB-DETALLE (encuadra lámina + detalle e imprime cada chequeo con su fuente)
  ;; o la apaga (vuelve a encuadrar la lámina). Primero el zoom, después la capa: un U lo revierte.
  (setq e (tblobjname "LAYER" "NB-DETALLE") est (nb:estado))
  (cond
    ((null e) (nb:sin-estado))
    ((minusp (cdr (assoc 62 (entget e))))
     (if (setq z (nb:zona (nb:dato "zona_detalle" est)))
       (command "_.ZOOM" "_W" (list (car z) (cadr z)) (list (caddr z) (cadddr z))))
     (command "_.-LAYER" "_ON" "NB-DETALLE" "")
     (foreach l (nb:detalle-leer) (nb:decir l))
     (princ "\nNextBrick: detalle a la vista (capa NB-DETALLE, a la derecha de la lámina). NBDETALLE otra vez lo oculta."))
    (T
     (if (setq z (nb:zona (nb:dato "zona" est)))
       (command "_.ZOOM" "_W" (list (car z) (cadr z)) (list (caddr z) (cadddr z))))
     (if (= (strcase (getvar "CLAYER")) "NB-DETALLE") (setvar "CLAYER" "0"))
     (command "_.-LAYER" "_OFF" "NB-DETALLE" "")
     (princ "\nNextBrick: detalle oculto (capa NB-DETALLE apagada).")))
  T)

(defun c:NBDETALLE () (nb:comando 'nb:detalle-alternar))

(defun c:NBRUN ()
  (nb:comando
    '(lambda (/ p)
       (if (setq p (nb:pendiente-leer))
         (progn (princ (strcat "\nNextBrick: pedido pendiente (app web o agente): " (car p) "."))
                (nb:pendiente-ejecutar p))
         (princ "\nNextBrick: no hay pedidos pendientes de la app web ni de un agente.")))))

(defun c:NBDEMO () (nb:comando 'nb:demo))

(defun c:NBMUEVE () (nb:comando 'nb:mover))
(defun c:NBMOVER () (c:NBMUEVE))          ; el mismo comando, con otros nombres
(defun c:MOVEBUILDING () (c:NBMUEVE))

(defun c:NBESCUCHA () (nb:comando 'nb:escuchar))

;;; ---------------------------------------------------------------------------
;;;  NB2DMODE / NB3DMODE: la planta o el edificio en 3D, en el mismo dibujo
;;; ---------------------------------------------------------------------------
;;; El DXF de un proyecto (herramienta exportar_dxf_3d del MCP) trae las dos cosas: la planta en sus capas de
;;; siempre (A-*, E-*, S-*, EL-*) y el edificio levantado, una capa por material (NB3D-*). Estos dos comandos
;;; prenden unas y apagan las otras, giran la vista y cambian el estilo visual. No dibujan ni borran nada y no
;;; necesitan el puente. En un dibujo sin capas NB3D (la lámina de una VIT en su lote) solo giran la vista.

(setq nb:*capas-planta* "A-*,E-*,S-*,EL-*")   ; la misma lista que CAPAS_2D en nextbrick_cad/dxf3d.py

(defun nb:hay-capas-p (patron / c hay)
  (setq c (tblnext "LAYER" T))
  (while (and c (not hay))
    (if (wcmatch (strcase (cdr (assoc 2 c))) patron) (setq hay T))
    (setq c (tblnext "LAYER")))
  hay)

(defun nb:intenta (args)   ; un (command ...) que, si esa versión de AutoCAD no lo conoce, no corta lo demás
  (vl-catch-all-apply '(lambda () (apply 'command args))))

;; Sombreado: el estilo de AutoCAD dibuja por omisión las aristas tapadas (se ve todo a través de los muros) y su
;; luz por omisión deja los colores a menos de la mitad. Aquí se apagan las aristas tapadas y se ponen tres luces
;; distantes propias (una vez por dibujo): así cada material se ve macizo y con su color. Probado en AutoCAD 2027
;; para Mac con ventana; nada de esto corre con nb:*sin-sombra*.
(defun nb:pone (var valor) (vl-catch-all-apply 'setvar (list var valor)))

(defun nb:aristas-ocultas (ver)
  (nb:pone "VSOBSCUREDEDGES" (if ver 1 0))
  (nb:pone "VSINTERSECTIONEDGES" 0))

(defun nb:hay-luces-p (/ ss i hay)
  (if (setq ss (ssget "_X" '((0 . "LIGHT"))))
    (progn
      (setq i 0)
      (while (and (< i (sslength ss)) (not hay))
        (if (wcmatch (strcase (cdr (assoc 1 (entget (ssname ss i))))) "NB-LUZ*") (setq hay T))
        (setq i (1+ i)))))
  hay)

(defun nb:luz (nombre hacia fuerza / antes e ed)
  (setq antes (entlast))
  (nb:intenta (list "_.DISTANTLIGHT" '(0.0 0.0 0.0) hacia ""))
  (setq e (entlast))
  (if (and e (not (eq e antes)) (= (cdr (assoc 0 (setq ed (entget e)))) "LIGHT"))
    (entmod (subst (cons 1 nombre) (assoc 1 ed) (subst (cons 40 fuerza) (assoc 40 ed) ed)))))

(defun nb:luces ()
  (nb:pone "LIGHTINGUNITS" 0)      ; con unidades fotométricas AutoCAD apaga las luces distantes
  (nb:pone "DEFAULTLIGHTING" 0)
  (if (not (nb:hay-luces-p))
    (progn
      (nb:luz "NB-LUZ-SOL" '(0.6 1.0 -0.9) 1.6)        ; desde el suroeste y arriba: la fachada que se ve al abrir
      (nb:luz "NB-LUZ-LADO" '(1.0 0.35 -0.5) 0.95)      ; el costado
      (nb:luz "NB-LUZ-RELLENO" '(-0.7 -0.8 -0.5) 0.6)  ; para que la cara de atrás no quede negra al orbitar
      (setvar "CLAYER" "0"))))

;; Encuadre: el dibujo puede traer el barrio (capas NBCTX-*), mucho más grande que el edificio, y «zoom extensión»
;; dejaría el edificio chico. El DXF 3D trae el encuadre del edificio en variables del dibujo (USERI1 = 3 lo marca):
;; USERR1..3 el centro, USERR4 el alto de la vista en 3D y USERR5 en planta (dxf3d.py).
(defun nb:encuadra (tres)
  (if (and (= (getvar "USERI1") 3) (> (getvar "USERR4") 0.0))
    (nb:intenta (list "_.ZOOM" "_C"
                      (if tres (list (getvar "USERR1") (getvar "USERR2") (getvar "USERR3"))
                               (list (getvar "USERR1") (getvar "USERR2")))
                      (getvar (if tres "USERR4" "USERR5"))))
    (nb:intenta (list "_.ZOOM" "_E"))))

;; Capas de un proyecto (dxf3d.py y dxf_detalles.py): NB3D-* el edificio, NBCTX-* el barrio, A-* la planta de
;; arquitectura, E-*/S-*/EL-* las redes, NBDET-* la hoja de detalles de Cady, NBOPT-ECO-*/NBOPT-UF-* las mejores
;; mejoras (-2D, -3D y -TXT) y NB2D-RELLENO los muros rellenos de la versión visual.
(setq nb:*capas-2d* "A-*,NBDET-*")        ; lo que se ve en 2D: arquitectura y la hoja de detalles
(setq nb:*capas-redes* "E-*,S-*,EL-*")    ; las redes, con NBREDES

(defun nb:capas (modo patron)   ; "_ON" o "_OFF" sobre las capas que calzan; si no hay ninguna, no hace nada
  (if (nb:hay-capas-p (strcase patron)) (nb:intenta (list "_.-LAYER" modo patron ""))))

(defun nb:en-3d-p (/ d)         ; la vista actual no mira desde arriba
  (setq d (getvar "VIEWDIR"))
  (or (> (abs (car d)) 1e-6) (> (abs (cadr d)) 1e-6)))

(defun nb:vista-guardada (nombre)   ; las vistas que trae el DXF: NB-2D, NB-PLANTA, NB-DETALLES, NB-D1...
  (if (tblsearch "VIEW" nombre) (progn (nb:intenta (list "_.-VIEW" "_R" nombre)) T)))

(defun nb:capas-optimas (tres / s)  ; las mejoras elegidas con NBOPTIMAL, en la vista en que se está
  (nb:capas "_OFF" "NBOPT-*")
  (if nb:*optima*
    (progn
      (setq s (strcat "NBOPT-" nb:*optima* "-"))
      (nb:capas "_ON" (if tres (strcat s "3D") (strcat s "2D," s "TXT"))))))

;; La versión visual (NBAESTHETIC) o la sobria. En 3D: sombreado con el color de cada material y luces propias, o
;; líneas ocultas (el volumen, sin color). En 2D: los muros rellenos y los grosores de línea a la vista, o la
;; planta a línea. AcCoreConsole (AutoCAD sin ventana, el de las pruebas) no tiene gráficos y se cae con VSCURRENT:
;; allí se pone nb:*sin-sombra* en T.
(defun nb:estetica-aplica (tres)
  (if tres
    (if (not nb:*sin-sombra*)
      (progn
        (nb:intenta (list "_.VSCURRENT" (if nb:*estetica* "_E" "_H")))   ; sombreado con aristas / líneas ocultas
        (if nb:*estetica* (progn (nb:luces) (setq nb:*rayos* nil) (nb:aristas-ocultas nil)))
        (nb:encuadra T)))   ; cambiar de estilo visual o crear las luces mueve el encuadre
    (progn
      (if (not nb:*sin-sombra*) (nb:intenta (list "_.VSCURRENT" "_2")))
      (nb:capas (if nb:*estetica* "_ON" "_OFF") "NB2D-RELLENO")
      (nb:pone "LWDISPLAY" (if nb:*estetica* 1 0)))))

(defun nb:modo-vista (tres / eco hay3)
  (vl-catch-all-apply 'nb:latido nil)
  (setq eco (getvar "CMDECHO") hay3 (nb:hay-capas-p "NB3D-*"))
  (setvar "CMDECHO" 0)
  (if (= (getvar "TILEMODE") 0) (setvar "TILEMODE" 1))
  (if hay3
    (progn
      (setvar "CLAYER" "0")   ; apagar la capa actual haría una pregunta en medio del comando
      (nb:capas (if tres "_ON" "_OFF") "NB3D-*,NBCTX-*")
      (nb:capas "_OFF" nb:*capas-planta*)
      (nb:capas "_OFF" "NBDET-*,NB2D-RELLENO")
      (if (not tres)
        (progn (nb:capas "_ON" nb:*capas-2d*) (if nb:*redes* (nb:capas "_ON" nb:*capas-redes*))))
      (nb:capas-optimas tres)))
  (nb:intenta (list "_.-VIEW" (if tres "_SWISO" "_TOP")))
  (if tres (nb:encuadra T) (if (not (nb:vista-guardada "NB-2D")) (nb:encuadra nil)))
  ;; El estilo visual va al final: si falla, las capas y la vista ya quedaron.
  (nb:estetica-aplica tres)
  (if (not tres) (if (not (nb:vista-guardada "NB-2D")) (nb:encuadra nil)))
  (setvar "CMDECHO" eco)
  (princ (strcat "\nNextBrick: "
                 (cond ((and tres hay3) "vista 3D: una capa por material (NB3D-...). Orbite con Mayus + rueda del mouse. NBAESTHETIC pone la versión visual, NBOPTIMAL muestra las mejores mejoras de material, NBRAYOSX deja ver las instalaciones y NB2DMODE vuelve a la planta.")
                       (tres "vista 3D. Este dibujo no trae el edificio levantado (capas NB3D-...): abra el proyecto desde la app.")
                       (hay3 "vista 2D: la planta con sus capas. A la derecha, la hoja de detalles de Cady (NBHOJA la encuadra). NB3DMODE pasa al edificio en 3D, NBAESTHETIC pone la versión visual y NBOPTIMAL muestra las mejores mejoras de material.")
                       (T "vista 2D, en planta."))))
  (princ))

(defun c:NB3DMODE () (nb:modo-vista T))
(defun c:NB2DMODE () (nb:modo-vista nil))
(defun c:NBRAYOSX ()   ; ver las instalaciones a través de los muros (aristas tapadas a la vista), y volver
  (vl-catch-all-apply 'nb:latido nil)
  (setq nb:*rayos* (not nb:*rayos*))
  (if (not nb:*sin-sombra*) (nb:aristas-ocultas nb:*rayos*))
  (princ (strcat "\nNextBrick: "
                 (if nb:*rayos* "rayos X: se ven las instalaciones a través de los muros. NBRAYOSX otra vez lo apaga."
                                "muros macizos.")))
  (princ))
(defun c:NB3D () (c:NB3DMODE))          ; los mismos comandos, más cortos
(defun c:NB2D () (c:NB2DMODE))

;;; ---------------------------------------------------------------------------
;;;  NBAESTHETIC, NBOPTIMAL, NBREDES, NBHOJA: la versión visual y las mejoras de Cady
;;; ---------------------------------------------------------------------------
(defun nb:estetica (/ eco tres)
  (vl-catch-all-apply 'nb:latido nil)
  (setq eco (getvar "CMDECHO") tres (nb:en-3d-p))
  (setvar "CMDECHO" 0)
  (setvar "CLAYER" "0")
  (setq nb:*estetica* (not nb:*estetica*))
  (nb:estetica-aplica tres)
  (setvar "CMDECHO" eco)
  (princ (strcat "\nNextBrick: "
                 (cond ((and nb:*estetica* tres) "versión visual: cada material con su color, con luz y sombra. NBAESTHETIC otra vez vuelve a las líneas.")
                       (nb:*estetica* "versión visual: muros rellenos y grosores de línea. NBAESTHETIC otra vez vuelve a la planta a línea.")
                       (tres "versión sobria: el volumen a línea, sin color.")
                       (T "versión sobria: la planta a línea."))))
  (princ))
(defun c:NBAESTHETIC () (nb:estetica))
(defun c:NBAESTHETHIC () (nb:estetica))   ; como se suele escribir de apuro
(defun c:NBESTETICA () (nb:estetica))

;; La lista de mejoras viene escrita en el dibujo (textos de la capa NBOPT-...-TXT): se repite en la línea de
;; comandos, de arriba hacia abajo.
(defun nb:lista-optima (capa / ss i ed lst)
  (if (setq ss (ssget "_X" (list '(0 . "TEXT") (cons 8 capa))))
    (progn
      (setq i 0)
      (while (< i (sslength ss))
        (setq ed (entget (ssname ss i)))
        (setq lst (cons (cons (caddr (assoc 10 ed)) (cdr (assoc 1 ed))) lst) i (1+ i)))
      (foreach par (vl-sort lst '(lambda (a b) (> (car a) (car b))))
        (princ (strcat "\n  " (cdr par)))))))

(defun nb:optimal (/ eco sig op tres)
  (vl-catch-all-apply 'nb:latido nil)
  (if (not (nb:hay-capas-p "NBOPT-*"))
    (princ "\nNextBrick: este dibujo no trae las mejoras de Cady (capas NBOPT-...): abra el proyecto desde la app.")
    (progn
      (setq sig (cond ((null nb:*optima*) "Ecologica") ((= nb:*optima* "ECO") "ecoNomica") (T "Apagar")))
      (initget "Ecologica ecoNomica Apagar")
      (setq op (getkword (strcat "\nMejoras óptimas de material [Ecologica/ecoNomica/Apagar] <" sig ">: ")))
      (if (null op) (setq op sig))
      (setq nb:*optima* (cond ((= op "Ecologica") "ECO") ((= op "ecoNomica") "UF") (T nil)))
      (setq eco (getvar "CMDECHO") tres (nb:en-3d-p))
      (setvar "CMDECHO" 0)
      (setvar "CLAYER" "0")
      (nb:capas-optimas tres)
      (setvar "CMDECHO" eco)
      (if nb:*optima*
        (progn
          (princ (strcat "\nNextBrick: las mejores mejoras, "
                         (if (= nb:*optima* "ECO") "más ecológicas (verde)" "más económicas (azul)")
                         (if tres ", sobre el edificio." ", sobre la planta y marcadas en la hoja de detalles.")))
          (nb:lista-optima (strcat "NBOPT-" nb:*optima* "-TXT"))
          (princ "\n  NBOPTIMAL otra vez pasa a la siguiente (ecológica, económica, apagar)."))
        (princ "\nNextBrick: mejoras apagadas: el proyecto como llegó."))))
  (princ))
(defun c:NBOPTIMAL () (nb:optimal))
(defun c:NBOPTIMO () (nb:optimal))

(defun c:NBREDES (/ eco)   ; en la planta, prende o apaga las redes (estructura, sanitario, eléctrico)
  (vl-catch-all-apply 'nb:latido nil)
  (setq nb:*redes* (not nb:*redes*) eco (getvar "CMDECHO"))
  (setvar "CMDECHO" 0)
  (setvar "CLAYER" "0")
  (if (not (nb:en-3d-p)) (nb:capas (if nb:*redes* "_ON" "_OFF") nb:*capas-redes*))
  (setvar "CMDECHO" eco)
  (princ (strcat "\nNextBrick: " (if nb:*redes* "redes a la vista en la planta (estructura, sanitario y eléctrico)."
                                                "redes apagadas: queda la arquitectura.")))
  (princ))

(defun nb:ir-a (vista que / eco)
  (vl-catch-all-apply 'nb:latido nil)
  (setq eco (getvar "CMDECHO"))
  (setvar "CMDECHO" 0)
  (if (nb:en-3d-p)
    (princ "\nNextBrick: eso se ve en la planta. Escriba NB2DMODE primero.")
    (if (nb:vista-guardada vista)
      (princ (strcat "\nNextBrick: " que "."))
      (princ "\nNextBrick: este dibujo no trae la hoja de detalles de Cady: abra el proyecto desde la app.")))
  (setvar "CMDECHO" eco)
  (princ))
(defun c:NBHOJA () (nb:ir-a "NB-DETALLES" "la hoja de detalles completa"))
(defun c:NBPLANTA () (nb:ir-a "NB-PLANTA" "la planta"))
(defun c:NBD1 () (nb:ir-a "NB-D1" "detalle D1"))
(defun c:NBD2 () (nb:ir-a "NB-D2" "detalle D2"))
(defun c:NBD3 () (nb:ir-a "NB-D3" "detalle D3"))
(defun c:NBD4 () (nb:ir-a "NB-D4" "detalle D4"))

(defun c:NBAYUDA ()
  (vl-catch-all-apply 'nb:latido nil)
  (foreach l
    (list
      ""
      (strcat "NextBrick · VIT en el lote · nextbrick.lsp " nb:*version*)
      "  NBDIBUJA    elige VIT, lote y régimen; el motor pone la casa y dibuja todo"
      "  NBMUEVE     mueve la casa con el teclado y el motor la verifica en cada paso:"
      "              I izquierda, D derecha, F fondo, C calle (1 m; P cambia el paso), G la gira,"
      "              M la mejor posición, L con un clic, S termina (también MOVEBUILDING o NBMOVER)"
      "  NBVERIFICA  si movió o giró la casa a mano (capa NB-HUELLA), la verifica donde quedó"
      "  NBREGIMEN   cambia entre norma general y art. 6.2.9 y vuelve a verificar"
      "  NBLOTE      otro lote de la lista (misma VIT)"
      "  NBVIT       otra VIT de la lista (mismo lote)"
      "  NBMEJOR     el motor busca la mejor posición válida y mueve la casa allí"
      "  NBDETALLE   muestra u oculta el detalle: cada chequeo con su fuente (capa NB-DETALLE)"
      "  NBRUN       ejecuta el pedido pendiente de la app web o de un agente (MCP)"
      "  NBESCUCHA   AutoCAD dibuja solo lo que se pide en la app web, hasta Esc (con el puente en modo"
      "              un clic, el puente lo escribe por usted)"
      "  NBDEMO      demo guiada: Enter avanza escena por escena; NBDEMO 4 parte en la 4"
      "Proyecto abierto desde la app (planta, edificio en 3D y la hoja de detalles de Cady):"
      "  NB3DMODE    el edificio en 3D, una capa por material"
      "  NB2DMODE    de vuelta a la planta en 2D, con la hoja de detalles a la derecha"
      "  NBAESTHETIC la versión visual: en 3D, color, luz y sombra; en 2D, muros rellenos (otra vez, la apaga)"
      "  NBOPTIMAL   las mejores mejoras de material: ecológica (verde), económica (azul) o apagar"
      "  NBHOJA      encuadra la hoja de detalles; NBD1 a NBD4, un detalle; NBPLANTA, la planta"
      "  NBREDES     en la planta, prende o apaga las redes (estructura, sanitario, eléctrico)"
      "  NBRAYOSX    en 3D, deja ver las instalaciones a través de los muros (y otra vez, lo apaga)"
      "  NBAYUDA     esta ayuda"
      "Rojo (capa NB-FALLA) = lo que no cumple; el cuadro de rótulos dice el veredicto y qué mirar."
      "Cmd+Z deshace un comando NextBrick entero."
      (strcat "Carpeta del puente: " (nb:carpeta)
              (if (nb:puente-vivo-p) "  (puente: corriendo)" "  (puente: sin señales)")))
    (princ (strcat "\n" l)))
  (princ))

;;; ---------------------------------------------------------------------------
;;;  Al cargar: el pedido del enlace «Abrir en AutoCAD» y el de «un clic»
;;; ---------------------------------------------------------------------------
;;; Dos maneras de que nextbrick.lsp atienda solo, al cargarse, el pedido que dejó la app (como NBRUN):
;;; 1. «Un clic» (puente.py --un-clic o --teclas): el puente deja un-clic.txt (hora, id del pedido, «cargando»,
;;;    escuchar 1/0) y escribe en la línea de comandos (load "<ruta de nextbrick.lsp>"). Al cargarse, si un-clic.txt
;;;    tiene menos de 90 s, contesta en lisp.txt («saludo=<id>»), borra la nota y atiende el pedido en ESTE dibujo,
;;;    sea cual sea (la línea de comandos está libre: el puente acaba de escribir ahí). Después el puente escribe
;;;    NBESCUCHA (el segundo paso del apretón de manos): nextbrick.lsp no se queda escuchando por su cuenta al
;;;    cargarse, porque un bucle durante la carga podría congelar la apertura del dibujo.
;;; 2. El enlace con AutoCAD cerrado abre un DXF con la lámina y deja abrir.txt (hora, id, nombre del DXF): si
;;;    nextbrick.lsp se carga en ESE dibujo antes de 3 minutos (por ejemplo, desde «Cargar al inicio»), lo atiende.
;;;    Como la carga de inicio ocurre mientras el dibujo se abre (AutoCAD pide no usar comandos ahí), se deja para
;;;    S::STARTUP. En otro dibujo, o más tarde, no hace nada (queda para NBRUN).
;;; AutoCAD para Mac no tiene reactores (vlr-*) ni ActiveX: nada puede quedar escuchando sin ocupar la línea de
;;; comandos; para seguir atendiendo la app, NBESCUCHA. (setq nb:*no-atender-al-cargar* T) apaga las dos.

(defun nb:un-clic-leer (/ l)
  ;; Las líneas de un-clic.txt si es fresco (menos de 90 s) y dice «cargando»: (hora id "cargando" escuchar)
  (setq l (nb:leer-lineas (nb:ruta "un-clic.txt")))
  (if (and l (cadr l) (= (caddr l) "cargando")
           (< (abs (- (nb:segundos (getvar "CDATE")) (nb:segundos (atof (car l))))) 90))
    l))

(defun nb:abrir-pendiente-p (/ l p)
  (setq l (nb:leer-lineas (nb:ruta "abrir.txt")) p (nb:pendiente-leer))
  (and l p (cadr l) (caddr l)
       (= (cadr p) (cadr l))
       (= (strcase (getvar "DWGNAME")) (strcase (caddr l)))
       (< (abs (- (nb:segundos (getvar "CDATE")) (nb:segundos (atof (car l))))) 180)))

(defun nb:al-cargar ()
  (if (and (not nb:*no-atender-al-cargar*) (nb:abrir-pendiente-p) (nb:puente-vivo-p))
    (progn
      (nb:borrar (nb:ruta "abrir.txt"))
      (princ "\nNextBrick: este dibujo lo abrió el enlace de la app; el motor lo deja vivo (NBMUEVE, NBVERIFICA).")
      (c:NBRUN)
      (princ "\nNextBrick: para que AutoCAD siga atendiendo la app solo, escriba NBESCUCHA.")))
  (princ))

(defun nb:al-cargar-un-clic (escuchar)
  ;; Lo cargó el puente («un clic»): atiende ya el pedido pendiente, en este dibujo.
  (nb:borrar (nb:ruta "un-clic.txt"))
  (nb:borrar (nb:ruta "abrir.txt"))       ; la nota del enlace, si la había, queda atendida aquí
  (if (and (nb:pendiente-leer) (nb:puente-vivo-p))
    (progn
      (princ "\nNextBrick: el puente me cargó (un clic); dibujo lo que pidió la app.")
      (c:NBRUN)))
  (if escuchar
    (princ "\nNextBrick: ahora el puente escribe NBESCUCHA: AutoCAD queda escuchando a la app (Esc para salir).")
    (princ "\nNextBrick: listo. AutoCAD queda libre: el próximo clic en la app lo vuelve a dibujar."))
  (princ))

(defun-q nb:al-cargar-q () (nb:al-cargar))   ; lo que se agrega a S::STARTUP (una lista: defun-q)

(defun nb:al-cargar-despues ()
  ;; 1. Lo cargó el puente (un-clic.txt fresco): se atiende ya, en este dibujo.
  ;; 2. Al cargar desde «Cargar al inicio» o acaddoc.lsp, el dibujo todavía no termina de abrirse y AutoCAD pide no
  ;;    usar comandos: se deja para S::STARTUP, que AutoCAD llama después. En un guion (CMDACTIVE 4: así lo prueba
  ;;    AcCoreConsole) o si S::STARTUP no se puede extender, se atiende ya. Con APPLOAD a mano, S::STARTUP no
  ;;    vuelve a correr: se avisa que NBRUN lo dibuja.
  (cond
    (nb:*no-atender-al-cargar* nil)
    (nb:*saludo* (nb:al-cargar-un-clic (= (cadddr nb:*un-clic*) "1")))
    ((= 4 (logand 4 (getvar "CMDACTIVE"))) (nb:al-cargar))
    ((not (nb:abrir-pendiente-p)))
    ((or (null S::STARTUP) (= (type S::STARTUP) 'LIST))
     (setq S::STARTUP (append S::STARTUP nb:al-cargar-q))
     (princ "\nNextBrick: este dibujo lo abrió el enlace de la app: si no queda vivo solo, escriba NBRUN."))
    (T (nb:al-cargar))))

(defun nb:anunciar (/ l)
  ;; lisp.txt: NextBrick se cargó en este dibujo (la primera línea, para personas; el resto, clave=valor).
  (if (nb:asegurar-carpeta)
    (nb:escribir (nb:ruta "lisp.txt")
                 (strcat "nextbrick.lsp " nb:*version* " cargado en " (getvar "DWGNAME") " " (rtos (getvar "CDATE") 2 6)
                         "\nversion=" nb:*version*
                         "\ndibujo=" (getvar "DWGNAME")
                         "\ncarpeta_dibujo=" (getvar "DWGPREFIX")
                         "\nhora=" (rtos (getvar "CDATE") 2 6)
                         "\nsaludo=" (if nb:*saludo* nb:*saludo* "")
                         "\n"))))

;;; ---------------------------------------------------------------------------
;;;  Al cargar
;;; ---------------------------------------------------------------------------

(setq nb:*un-clic* (if (not nb:*no-atender-al-cargar*) (nb:un-clic-leer))
      nb:*saludo* (cadr nb:*un-clic*))
(nb:anunciar)
(princ (strcat "\nNextBrick " nb:*version* " cargado (incluye " nb:*incluye* "). Escriba NBAYUDA para ver los comandos ("
               (if (nb:puente-vivo-p) "puente corriendo" "el puente aún no da señales") ")."))
(nb:al-cargar-despues)
(setq nb:*saludo* nil)
(princ)
