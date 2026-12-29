/* The Python side of groundLink.h: only what Python may configure and read. */
%module groundLink

%include "architecture/utilities/bskException.swg"
%default_bsk_exception();

%{
#include "groundLink.h"
%}

%pythoncode %{
from Basilisk.architecture.swig_common_model import *
%}
%include "std_string.i"
%include "std_vector.i"
%template() std::vector<double>;
%include "stdint.i"
%include "swig_conly_data.i"
%include "sys_model.i"
%include "groundLink.h"

%include "architecture/msgPayloadDefC/RWAvailabilityMsgPayload.h"
struct RWAvailabilityMsg_C;

%pythoncode %{
import sys
protectAllClasses(sys.modules[__name__])
%}
