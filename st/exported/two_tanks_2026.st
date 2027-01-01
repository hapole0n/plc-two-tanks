PROGRAM two_tanks_2026
VAR
    Polowa1 AT %I1.0 : BOOL; (* half mark of tank 1 *)
    Pelny1 AT %I1.1 : BOOL; (* full mark of tank 1 *)
    Polowa2 AT %I1.2 : BOOL; (* half mark of tank 2 *)
    Pelny2 AT %I1.3 : BOOL; (* full mark of tank 2 *)
    Zrodlo AT %I1.4 : BOOL; (* there is water in the source *)
    Kasuj AT %I1.5 : BOOL; (* button: clear the alarms *)
    Zbiornik1 AT %Q0.0 : BOOL; (* pump of tank 1 *)
    Zbiornik2 AT %Q0.1 : BOOL; (* pump of tank 2 *)
    Awaria AT %Q0.2 : BOOL; (* lamp: alarm *)
    BrakWody AT %Q0.3 : BOOL; (* lamp: the source is empty *)
    Sprawdz AT %Q0.4 : BOOL; (* lamp: no filling for a long time, look at the half sensor *)
    Nalewanie1 AT %M0.0 : BOOL; (* tank 1 is being filled *)
    Nalewanie2 AT %M0.1 : BOOL; (* tank 2 is being filled *)
END_VAR
VAR RETAIN
    Alarm1 AT %M1.0 : BOOL; (* fault at tank 1, stays after a power cut *)
    Alarm2 AT %M1.1 : BOOL; (* fault at tank 2, stays after a power cut *)
END_VAR
VAR
    T_dol1 : TON;
    T_gora1 : TON;
    T_czujniki1 : TON;
    T_dol2 : TON;
    T_gora2 : TON;
    T_czujniki2 : TON;
    T_czeka1 : TON;
    T_czeka2 : TON;
END_VAR

(* Network 1: clear the alarms *)
IF Kasuj THEN Alarm1 := FALSE; END_IF;
IF Kasuj THEN Alarm2 := FALSE; END_IF;

(* Network 2: tank 1: start below the half mark *)
IF NOT Polowa1 AND NOT Pelny1 AND Zrodlo AND NOT Alarm1 THEN Nalewanie1 := TRUE; END_IF;

(* Network 3: tank 1: half not reached in time, full not reached in time, full without half *)
T_dol1(IN := Nalewanie1 AND NOT Polowa1, PT := T#80s);
T_gora1(IN := Nalewanie1 AND Polowa1, PT := T#45s);
T_czujniki1(IN := Pelny1 AND NOT Polowa1, PT := T#1s);
IF T_dol1.Q OR T_gora1.Q OR T_czujniki1.Q THEN Alarm1 := TRUE; END_IF;

(* Network 4: tank 1: end of filling *)
IF Pelny1 OR NOT Zrodlo OR Alarm1 THEN Nalewanie1 := FALSE; END_IF;

(* Network 5: tank 1: the pump looks at the full mark once more *)
Zbiornik1 := Nalewanie1 AND NOT Pelny1 AND Zrodlo AND NOT Alarm1;

(* Network 6: tank 2: start below the half mark *)
IF NOT Polowa2 AND NOT Pelny2 AND Zrodlo AND NOT Alarm2 THEN Nalewanie2 := TRUE; END_IF;

(* Network 7: tank 2: half not reached in time, full not reached in time, full without half *)
T_dol2(IN := Nalewanie2 AND NOT Polowa2, PT := T#80s);
T_gora2(IN := Nalewanie2 AND Polowa2, PT := T#45s);
T_czujniki2(IN := Pelny2 AND NOT Polowa2, PT := T#1s);
IF T_dol2.Q OR T_gora2.Q OR T_czujniki2.Q THEN Alarm2 := TRUE; END_IF;

(* Network 8: tank 2: end of filling *)
IF Pelny2 OR NOT Zrodlo OR Alarm2 THEN Nalewanie2 := FALSE; END_IF;

(* Network 9: tank 2: the pump looks at the full mark once more *)
Zbiornik2 := Nalewanie2 AND NOT Pelny2 AND Zrodlo AND NOT Alarm2;

(* Network 10: lamps *)
Awaria := Alarm1 OR Alarm2;

(* Network 11 *)
BrakWody := NOT Zrodlo;

(* Network 12: waiting between the marks for longer than the slowest normal use of the water *)
T_czeka1(IN := Polowa1 AND NOT Pelny1 AND NOT Nalewanie1, PT := T#330s);
T_czeka2(IN := Polowa2 AND NOT Pelny2 AND NOT Nalewanie2, PT := T#330s);
Sprawdz := T_czeka1.Q OR T_czeka2.Q;

END_PROGRAM
