PROGRAM motor_set_reset_2025
VAR
    start AT %I1.0 : BOOL;
    Tag_2 AT %I1.1 : BOOL;
    Tag_7 AT %Q1.0 : BOOL; (* motor *)
END_VAR

(* Network 1 *)
IF start THEN Tag_7 := FALSE; END_IF;
IF Tag_2 THEN Tag_7 := TRUE; END_IF;

END_PROGRAM
