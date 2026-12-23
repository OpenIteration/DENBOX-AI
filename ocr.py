import Vision as V,Foundation as F
def read(p):
 handler=V.VNImageRequestHandler.alloc().initWithURL_options_(F.NSURL.fileURLWithPath_(str(p.absolute())),F.NSDictionary.dictionary())
 req=V.VNRecognizeTextRequest.new();req.setRecognitionLevel_(V.VNRequestTextRecognitionLevelAccurate)
 req.setAutomaticallyDetectsLanguage_(True)  # otherwise Chinese, Japanese and Arabic pages give no text at all
 ok,err=handler.performRequests_error_([req],None)
 if not ok:return ''
 return '\n'.join(str(r.topCandidates_(1)[0].string()) for r in req.results())
