PROGRAM motor_2025
VAR
    start AT %I1.0 : BOOL;
    Tag_2 AT %I1.1 : BOOL;
    silnik AT %Q1.0 : BOOL; (* motor *)
END_VAR

(* Network 1 *)
silnik := start OR Tag_2;

END_PROGRAM
